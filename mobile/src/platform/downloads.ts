import {
  completeHandler, createDownloadTask, getExistingDownloadTasks, setConfig, type DownloadTask,
} from '@kesha-antonov/react-native-background-downloader';
import type { ModelFile } from '../lib/types';
import { modelFileName, modelUri } from './disk';

/** Downloads run in the system's background service, so they continue when the app is closed. */
export type DownloadEvents = {
  progress: (model: ModelFile, received: number) => void;
  done: (model: ModelFile) => void;
  failed: (model: ModelFile, reason: string) => void;
  paused: (model: ModelFile, received: number) => void;
};

const tasks = new Map<string, DownloadTask>();

setConfig({
  progressInterval: 500,
  showNotificationsEnabled: true,
  notificationsGrouping: { enabled: false, texts: { downloadStarting: 'Starting…', downloadProgress: '{progress}%', downloadFinished: 'Ready to chat' } },
});

function follow(task: DownloadTask, model: ModelFile, on: DownloadEvents) {
  tasks.set(model.id, task);
  // A task that was cancelled or restarted can still report once more: ignore it.
  const current = () => tasks.get(model.id) === task;
  task
    .begin(() => {})
    .progress(({ bytesDownloaded }) => current() && on.progress(model, bytesDownloaded))
    .done(() => {
      if (!current()) return;
      tasks.delete(model.id);
      completeHandler(task.id);
      on.done(model);
    })
    .error(({ error }) => {
      if (!current()) return;
      tasks.delete(model.id);
      on.failed(model, error);
    });
}

export function startDownload(model: ModelFile, on: DownloadEvents) {
  const name = modelFileName(model.id);
  const task = createDownloadTask({
    id: name,
    url: model.url,
    destination: decodeURIComponent(modelUri(name).replace(/^file:\/\//, '')),
    metadata: { model },
  });
  follow(task, model, on);
  task.start();
}

/** Picks up downloads that were running or paused when the app was last closed. */
export async function restoreDownloads(on: DownloadEvents) {
  for (const task of await getExistingDownloadTasks()) {
    const model = (task.metadata as { model?: ModelFile } | undefined)?.model;
    if (!model?.id) continue; // The picture model's download: its own library picks that up.
    if (task.state === 'DONE') { completeHandler(task.id); on.done(model); continue; }
    if (task.state === 'FAILED' || task.state === 'STOPPED') continue;
    follow(task, model, on);
    if (task.state === 'PAUSED') on.paused(model, task.bytesDownloaded);
    else on.progress(model, task.bytesDownloaded);
  }
}

export const pauseDownload = async (id: string) => { await tasks.get(id)?.pause(); };

/** False when there is nothing left to resume and the download has to start again. */
export async function resumeDownload(id: string): Promise<boolean> {
  const task = tasks.get(id);
  if (!task) return false;
  await task.resume();
  return true;
}

export async function cancelDownload(id: string) {
  const task = tasks.get(id);
  tasks.delete(id);
  await task?.stop();
}
