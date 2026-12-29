import { activateKeepAwakeAsync, deactivateKeepAwake } from 'expo-keep-awake';
import { create } from 'zustand';
import { contextSize } from './lib/fit';
import { formatBytes, newId, titleFrom } from './lib/format';
import { imagePromptProblem, toTurns } from './lib/prompt';
import type { Chat, DeviceInfo, DownloadState, InstalledModel, Message, ModelFile, Settings } from './lib/types';
import * as disk from './platform/disk';
import * as downloads from './platform/downloads';
import * as llm from './platform/llm';
import * as painter from './platform/painter';

const DEFAULTS: Settings = {
  onboarded: false,
  activeModelId: null,
  instructions: 'You are a helpful assistant. Give clear, short answers.',
  temperature: 0.7,
  thinking: false,
  useGpu: false,
};

type Busy = {
  chatId: string;
  kind: 'loading' | 'writing' | 'painting';
  loadPct?: number;
  text: string;
  thinking: string;
};

type Painter = { installed: boolean; progress: number | null; error?: string };

type State = {
  ready: boolean;
  device: DeviceInfo;
  settings: Settings;
  chats: Chat[];
  installed: InstalledModel[];
  downloads: Record<string, DownloadState>;
  painter: Painter;
  /** The one answer or picture being made now. A phone can only do one at a time. */
  busy: Busy | null;

  start: () => void;
  set: (patch: Partial<Settings>) => void;

  download: (m: ModelFile) => string | null;
  pause: (id: string) => Promise<void>;
  resume: (id: string) => Promise<void>;
  cancel: (id: string) => Promise<void>;
  removeModel: (id: string) => Promise<void>;
  downloadPainter: () => Promise<void>;
  cancelPainter: () => void;
  removePainter: () => Promise<void>;

  send: (chatId: string | null, text: string, mode: 'chat' | 'picture') => string;
  retry: (chatId: string) => void;
  stop: () => void;
  removeChat: (id: string) => void;
  eraseAll: () => Promise<void>;
};

const errorText = (e: unknown) => (e instanceof Error ? e.message : String(e));

export const useApp = create<State>((set, get) => {
  let painterAbort: AbortController | null = null;
  let stopAsked = false;

  const saveSettings = (patch: Partial<Settings>) => {
    const settings = { ...get().settings, ...patch };
    set({ settings });
    disk.writeState('settings', settings);
  };
  const saveInstalled = (installed: InstalledModel[]) => {
    set({ installed });
    disk.writeState('installed', installed);
  };
  const setDownload = (model: ModelFile, patch: Partial<DownloadState> | null) =>
    set((s) => {
      const next = { ...s.downloads };
      if (patch) next[model.id] = { received: 0, status: 'active', ...next[model.id], ...patch, model };
      else delete next[model.id];
      return { downloads: next };
    });
  /** Does nothing if the chat was deleted meanwhile, so an unfinished answer can't bring it back. */
  const changeChat = (id: string, change: (messages: Message[]) => Message[]) => {
    const old = get().chats.find((c) => c.id === id);
    if (!old) return;
    const chat = { ...old, messages: change(old.messages), updatedAt: Date.now() };
    set((s) => ({ chats: [chat, ...s.chats.filter((c) => c.id !== id)] }));
    disk.writeChat(id, chat);
  };
  const addMessage = (id: string, m: Omit<Message, 'id'>) => changeChat(id, (ms) => [...ms, { id: newId(), ...m }]);

  const events: downloads.DownloadEvents = {
    progress: (m, received) => setDownload(m, { received, status: 'active', error: undefined }),
    paused: (m, received) => setDownload(m, { received, status: 'paused' }),
    failed: (m, reason) => {
      console.warn('Download failed', m.id, reason);
      setDownload(m, { status: 'failed', error: 'The download stopped. Check your connection and free space, then try again.' });
    },
    done: (m) => {
      const name = disk.modelFileName(m.id);
      try {
        disk.checkModel(name, m.bytes);
      } catch (e) {
        disk.remove(disk.modelUri(name));
        setDownload(m, { status: 'failed', received: 0, error: errorText(e) });
        return;
      }
      setDownload(m, null);
      saveInstalled([...get().installed.filter((x) => x.id !== m.id), { ...m, path: name, addedAt: Date.now() }]);
      if (!get().settings.activeModelId) saveSettings({ activeModelId: m.id });
    },
  };

  async function answer(chatId: string) {
    const { settings, installed, device } = get();
    const model = installed.find((m) => m.id === settings.activeModelId);
    if (!model) return addMessage(chatId, { role: 'assistant', text: '', error: 'Choose a model first, in the Models tab.' });
    stopAsked = false;
    set({ busy: { chatId, kind: 'loading', loadPct: 0, text: '', thinking: '' } });
    let latest: llm.Partial = { text: '', thinking: '' };
    let shownAt = 0;
    const patch = (p: Partial<Busy>) => set((s) => (s.busy ? { busy: { ...s.busy, ...p } } : {}));
    try {
      await activateKeepAwakeAsync('answer').catch(() => {});
      await llm.loadModel(
        { path: disk.modelUri(model.path), contextSize: contextSize(device.totalMemory), useGpu: settings.useGpu },
        (loadPct) => patch({ loadPct }),
      );
      if (stopAsked) return;
      patch({ kind: 'writing' });
      const messages = get().chats.find((c) => c.id === chatId)?.messages ?? [];
      const r = await llm.reply(toTurns(messages, settings.instructions), settings, (p) => {
        latest = p;
        // Fast phones make 40+ updates a second; redrawing for each would slow the answer down.
        if (Date.now() - shownAt < 80) return;
        shownAt = Date.now();
        patch(p);
      });
      const speed = r.tokensPerSecond ? ` · ${Math.max(1, Math.round(r.tokensPerSecond * 0.75))} words/s` : '';
      addMessage(chatId, {
        role: 'assistant',
        text: r.text.trim(),
        thinking: r.thinking || undefined,
        stopped: r.stopped || undefined,
        meta: model.name + speed,
        error: r.cutOff ? 'The answer reached its length limit. Ask it to continue.'
          : !r.text.trim() && !r.stopped ? 'The model gave an empty answer. Try again.' : undefined,
      });
    } catch (e) {
      addMessage(chatId, { role: 'assistant', text: latest.text, error: errorText(e) });
    } finally {
      set({ busy: null });
      deactivateKeepAwake('answer').catch(() => {});
    }
  }

  async function paintPicture(chatId: string, prompt: string) {
    const problem = imagePromptProblem(prompt)
      ?? (get().painter.installed ? null : 'Download the picture model first: Models, then Pictures.');
    if (problem) return addMessage(chatId, { role: 'assistant', picture: true, text: '', error: problem });
    stopAsked = false;
    set({ busy: { chatId, kind: 'painting', text: '', thinking: '' } });
    const began = Date.now();
    try {
      await activateKeepAwakeAsync('answer').catch(() => {});
      await llm.unloadModel(); // The two models don't fit in memory together.
      const png = await painter.paint(prompt);
      if (stopAsked || !get().chats.some((c) => c.id === chatId)) return;
      const image = disk.savePicture(newId(), png);
      addMessage(chatId, { role: 'assistant', picture: true, text: prompt, image, meta: `Made on your phone · ${Math.round((Date.now() - began) / 1000)} s` });
    } catch (e) {
      console.warn('Picture failed', e);
      addMessage(chatId, { role: 'assistant', picture: true, text: '', error: 'The picture couldn’t be made. Your phone may be low on memory: close other apps and try again.' });
    } finally {
      set({ busy: null });
      deactivateKeepAwake('answer').catch(() => {});
    }
  }

  return {
    ready: false,
    device: { name: '', totalMemory: 0, freeStorage: 0, supported: true },
    settings: DEFAULTS,
    chats: [],
    installed: [],
    downloads: {},
    painter: { installed: false, progress: null },
    busy: null,

    start: () => {
      if (get().ready) return;
      disk.prepareDisk();
      const settings = { ...DEFAULTS, ...disk.readState<Partial<Settings>>('settings') };
      const installed = (disk.readState<InstalledModel[]>('installed') ?? []).filter((m) => disk.modelExists(m.path));
      if (!installed.some((m) => m.id === settings.activeModelId)) settings.activeModelId = installed[0]?.id ?? null;
      set({
        ready: true,
        device: disk.deviceInfo(),
        settings,
        installed,
        chats: disk.readChats<Chat>().sort((a, b) => b.updatedAt - a.updatedAt),
        painter: { installed: disk.readState<boolean>('painter') ?? false, progress: null },
      });
      downloads.restoreDownloads(events).catch((e) => console.warn('Could not restore downloads', e));
    },
    set: saveSettings,

    download: (m) => {
      if (get().downloads[m.id]?.status === 'active') return null;
      const free = disk.freeStorage();
      // The system may keep a second copy for a moment while it moves the file into place.
      if (free < m.bytes * 1.1) return `This needs ${formatBytes(m.bytes * 1.1)} of free space and your phone has ${formatBytes(free)}. Delete something and try again.`;
      setDownload(m, { received: 0, status: 'active', error: undefined });
      downloads.startDownload(m, events);
      return null;
    },
    pause: async (id) => {
      const d = get().downloads[id];
      if (!d) return;
      await downloads.pauseDownload(id);
      if (get().downloads[id]) setDownload(d.model, { status: 'paused' });
    },
    resume: async (id) => {
      const d = get().downloads[id];
      if (!d) return;
      setDownload(d.model, { status: 'active', error: undefined });
      if (!(await downloads.resumeDownload(id))) downloads.startDownload(d.model, events);
    },
    cancel: async (id) => {
      const d = get().downloads[id];
      if (!d) return;
      setDownload(d.model, null);
      await downloads.cancelDownload(id);
      disk.remove(disk.modelUri(disk.modelFileName(id)));
    },
    removeModel: async (id) => {
      const m = get().installed.find((x) => x.id === id);
      if (!m) return;
      if (get().busy) get().stop();
      await llm.unloadModel();
      disk.remove(disk.modelUri(m.path));
      const rest = get().installed.filter((x) => x.id !== id);
      saveInstalled(rest);
      if (get().settings.activeModelId === id) saveSettings({ activeModelId: rest[0]?.id ?? null });
    },

    downloadPainter: async () => {
      if (get().painter.progress !== null) return;
      if (disk.freeStorage() < painter.PAINTER.bytes * 1.1) {
        return set({ painter: { installed: false, progress: null, error: `This needs ${formatBytes(painter.PAINTER.bytes * 1.1)} of free space.` } });
      }
      const abort = (painterAbort = new AbortController());
      set({ painter: { installed: false, progress: 0 } });
      try {
        await painter.downloadPainter((progress) => {
          if (!abort.signal.aborted) set({ painter: { installed: false, progress } });
        }, abort.signal);
        disk.writeState('painter', true);
        set({ painter: { installed: true, progress: null } });
      } catch (e) {
        if (!abort.signal.aborted) console.warn('Picture model download failed', e);
        set({ painter: { installed: false, progress: null, error: abort.signal.aborted ? undefined : 'The download stopped. Try again to carry on from where it was.' } });
      }
    },
    cancelPainter: () => painterAbort?.abort(),
    removePainter: async () => {
      disk.writeState('painter', false);
      set({ painter: { installed: false, progress: null } });
      await painter.deletePainter().catch((e) => console.warn('Could not delete picture model', e));
    },

    send: (chatId, text, mode) => {
      const existing = get().chats.find((c) => c.id === chatId);
      const id = existing?.id ?? newId();
      if (!existing) set((s) => ({ chats: [{ id, title: titleFrom(text), updatedAt: Date.now(), messages: [] }, ...s.chats] }));
      addMessage(id, { role: 'user', text: text.trim(), picture: mode === 'picture' || undefined });
      void (mode === 'picture' ? paintPicture(id, text.trim()) : answer(id));
      return id;
    },
    retry: (chatId) => {
      if (get().busy) return;
      const last = get().chats.find((c) => c.id === chatId)?.messages.at(-1);
      if (last?.role === 'assistant') {
        if (last.image) disk.deletePicture(last.image);
        changeChat(chatId, (ms) => ms.slice(0, -1));
      }
      const asked = get().chats.find((c) => c.id === chatId)?.messages.at(-1);
      if (asked) void (asked.picture ? paintPicture(chatId, asked.text) : answer(chatId));
    },
    stop: () => {
      stopAsked = true;
      void llm.stopReply();
    },
    removeChat: (id) => {
      if (get().busy?.chatId === id) get().stop();
      for (const m of get().chats.find((c) => c.id === id)?.messages ?? []) if (m.image) disk.deletePicture(m.image);
      set((s) => ({ chats: s.chats.filter((c) => c.id !== id) }));
      disk.deleteChat(id);
    },
    eraseAll: async () => {
      get().stop();
      painterAbort?.abort();
      for (const id of Object.keys(get().downloads)) await get().cancel(id);
      if (get().painter.installed) await get().removePainter();
      set({ chats: [], installed: [], settings: DEFAULTS });
      await llm.unloadModel();
      disk.eraseEverything();
    },
  };
});
