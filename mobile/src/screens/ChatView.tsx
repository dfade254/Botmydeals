import * as Clipboard from 'expo-clipboard';
import { useState } from 'react';
import { ActivityIndicator, FlatList, Image, KeyboardAvoidingView, Linking, Platform, Pressable, StyleSheet, Text, TextInput, View } from 'react-native';
import brand from '../../brand.json';
import type { Message } from '../lib/types';
import { pictureUri } from '../platform/disk';
import { confirm, tell } from '../dialogs';
import { Markdown } from '../Markdown';
import { useApp } from '../store';
import { c, radius } from '../theme';
import { Button, IconButton, Icon, t } from '../ui';

const IDEAS = ['Plan three cheap dinners for this week', 'Explain how a mortgage works, simply', 'Rewrite this so it sounds friendlier: '];

function report(m: Message) {
  confirm('Report this answer?', 'This opens an email with the answer in it. Nothing is sent until you press send.', 'Open email', () => {
    const body = `What was wrong with it?\n\n\n---\n${m.image ? `Picture made from: ${m.text}` : m.text}\n(${m.meta ?? ''})`;
    Linking.openURL(`mailto:${brand.supportEmail}?subject=${encodeURIComponent(`${brand.name}: reported answer`)}&body=${encodeURIComponent(body)}`)
      .catch(() => tell('No email app', `Write to ${brand.supportEmail} instead.`));
  });
}

function Thinking({ text, open: startOpen = false }: { text: string; open?: boolean }) {
  const [open, setOpen] = useState(startOpen);
  return (
    <Pressable accessibilityRole="button" accessibilityState={{ expanded: open }} onPress={() => setOpen(!open)} style={{ paddingVertical: 6, gap: 6 }}>
      <Text style={[t.label, { color: c.soft }]}>{open ? 'Hide thinking' : 'Show thinking'}</Text>
      {open ? <Text style={t.soft}>{text}</Text> : null}
    </Pressable>
  );
}

function Bubble({ m, last, onRetry }: { m: Message; last: boolean; onRetry: () => void }) {
  const [copied, setCopied] = useState(false);
  if (m.role === 'user') return <View style={s.mine}><Text selectable style={[t.body, { color: c.onAccent }]}>{m.text}</Text></View>;
  const copy = async () => {
    await Clipboard.setStringAsync(m.text);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };
  return (
    <View style={{ gap: 8 }}>
      {m.thinking ? <Thinking text={m.thinking} /> : null}
      {m.image ? <Image accessibilityLabel={m.text} source={{ uri: pictureUri(m.image) }} style={s.picture} /> : m.text ? <Markdown text={m.text} /> : null}
      {m.error ? <Text style={t.error}>{m.error}</Text> : null}
      {m.stopped ? <Text style={t.soft}>You stopped this answer.</Text> : null}
      <View style={s.actions}>
        {m.text && !m.image ? <IconButton name={copied ? 'check' : 'copy'} label={copied ? 'Copied' : 'Copy answer'} color={c.soft} onPress={() => void copy()} /> : null}
        {last ? <IconButton name="retry" label="Try again" color={c.soft} onPress={onRetry} /> : null}
        {brand.supportEmail && (m.text || m.image) ? <IconButton name="flag" label="Report answer" color={c.soft} onPress={() => report(m)} /> : null}
        {m.meta ? <Text style={[t.soft, { flexShrink: 1, marginLeft: 4 }]} numberOfLines={1}>{m.meta}</Text> : null}
      </View>
    </View>
  );
}

export function ChatView({ id, onOpen, onBack, goModels }: { id: string | null; onOpen: (id: string) => void; onBack: () => void; goModels: () => void }) {
  const app = useApp();
  const [text, setText] = useState('');
  const [mode, setMode] = useState<'chat' | 'picture'>('chat');
  const chat = app.chats.find((x) => x.id === id);
  const model = app.installed.find((m) => m.id === app.settings.activeModelId);
  const busy = app.busy?.chatId === id && id ? app.busy : null;
  const messages = chat?.messages ?? [];
  const missing = mode === 'chat' ? !model : !app.painter.installed;
  const canSend = !!text.trim() && !app.busy && !missing;

  const send = () => {
    if (!canSend) return;
    const chatId = app.send(id, text, mode);
    setText('');
    if (chatId !== id) onOpen(chatId);
  };

  return (
    <KeyboardAvoidingView style={{ flex: 1 }} behavior="padding">
      <View style={s.header}>
        <IconButton name="back" label="Back to chats" onPress={onBack} />
        <Pressable accessibilityRole="button" accessibilityHint="Opens models" onPress={goModels} style={{ flex: 1, minHeight: 44, justifyContent: 'center' }}>
          <Text numberOfLines={1} style={t.head}>{chat?.title ?? 'New chat'}</Text>
          <Text numberOfLines={1} style={t.soft}>{model ? `${model.name} · on this phone` : 'No model yet'}</Text>
        </Pressable>
      </View>

      {messages.length === 0 && !busy ? (
        <View style={s.empty}>
          <Text style={t.title}>What’s on your mind?</Text>
          <Text style={t.soft}>Answers are written on this phone. Small models make mistakes, so check anything important.</Text>
          {model && mode === 'chat' ? IDEAS.map((idea) => (
            <Pressable key={idea} accessibilityRole="button" onPress={() => setText(idea)} style={({ pressed }) => [s.idea, pressed && { opacity: 0.6 }]}>
              <Text style={t.body}>{idea.trim()}</Text>
            </Pressable>
          )) : null}
        </View>
      ) : (
        <FlatList
          inverted
          data={[...messages].reverse()}
          keyExtractor={(m) => m.id}
          keyboardShouldPersistTaps="handled"
          contentContainerStyle={{ padding: 20, gap: 20 }}
          ListHeaderComponent={busy ? (
            <View style={{ gap: 8 }} accessibilityLiveRegion="polite">
              {busy.thinking && !busy.text ? <Text style={t.soft} numberOfLines={6} ellipsizeMode="head">{busy.thinking}</Text> : null}
              {busy.text ? <Markdown text={busy.text} /> : (
                <View style={{ flexDirection: 'row', gap: 10, alignItems: 'center' }}>
                  <ActivityIndicator color={c.accent} />
                  <Text style={t.soft}>
                    {busy.kind === 'loading' ? `Starting the model… ${Math.round(busy.loadPct ?? 0)}%`
                      : busy.kind === 'painting' ? 'Making your picture. This can take a minute.' : busy.thinking ? 'Thinking…' : 'Reading your message…'}
                  </Text>
                </View>
              )}
            </View>
          ) : messages.at(-1)?.role === 'user' ? <Button kind="quiet" icon="retry" title="Get an answer" onPress={() => app.retry(chat!.id)} /> : undefined}
          renderItem={({ item, index }) => <Bubble m={item} last={index === 0 && !app.busy} onRetry={() => app.retry(chat!.id)} />}
        />
      )}

      <View style={s.composer}>
        {missing ? (
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            <Text style={[t.soft, { flex: 1 }]}>{mode === 'chat' ? 'You need a model before you can chat.' : 'Pictures need their own model.'}</Text>
            <Button title="Get a model" onPress={goModels} />
          </View>
        ) : null}
        <View style={s.inputRow}>
          <Pressable accessibilityRole="switch" accessibilityLabel="Make a picture" accessibilityState={{ checked: mode === 'picture' }}
            onPress={() => setMode(mode === 'chat' ? 'picture' : 'chat')} style={[s.round, mode === 'picture' && { backgroundColor: c.raised }]}>
            <Icon name="picture" color={mode === 'picture' ? c.accent : c.soft} />
          </Pressable>
          <TextInput
            value={text} onChangeText={setText} multiline rows={Platform.OS === 'web' ? 1 : undefined}
            placeholder={mode === 'chat' ? 'Message' : 'Describe a picture'} placeholderTextColor={c.soft}
            accessibilityLabel={mode === 'chat' ? 'Message' : 'Describe a picture'} style={s.input}
          />
          {busy && busy.kind !== 'painting' ? (
            <Pressable accessibilityRole="button" accessibilityLabel="Stop" onPress={app.stop} style={[s.round, { backgroundColor: c.text }]}>
              <View style={{ width: 14, height: 14, borderRadius: 3, backgroundColor: c.bg }} />
            </Pressable>
          ) : (
            <Pressable accessibilityRole="button" accessibilityLabel="Send" accessibilityState={{ disabled: !canSend }} disabled={!canSend} onPress={send}
              style={[s.round, { backgroundColor: canSend ? c.accent : c.raised }]}>
              <Icon name="send" color={canSend ? c.onAccent : c.soft} />
            </Pressable>
          )}
        </View>
        {app.busy && !busy ? <Text style={t.soft}>Busy in another chat. You can send when it’s done.</Text> : null}
      </View>
    </KeyboardAvoidingView>
  );
}

const s = StyleSheet.create({
  header: { flexDirection: 'row', alignItems: 'center', gap: 4, paddingHorizontal: 8, paddingVertical: 6, borderBottomWidth: 1, borderBottomColor: c.card },
  empty: { flex: 1, justifyContent: 'center', padding: 24, gap: 12 },
  idea: { backgroundColor: c.card, borderRadius: radius.m, padding: 14 },
  mine: { alignSelf: 'flex-end', maxWidth: '86%', backgroundColor: c.accent, borderRadius: radius.l, borderBottomRightRadius: 6, paddingHorizontal: 16, paddingVertical: 10 },
  picture: { width: '100%', maxWidth: 420, aspectRatio: 1, borderRadius: radius.l, backgroundColor: c.card },
  actions: { flexDirection: 'row', alignItems: 'center', marginLeft: -11 },
  composer: { padding: 12, gap: 10 },
  inputRow: { flexDirection: 'row', alignItems: 'flex-end', gap: 4, backgroundColor: c.card, borderRadius: 26, padding: 4 },
  input: { flex: 1, color: c.text, fontSize: 16, lineHeight: 22, maxHeight: 140, minHeight: 44, paddingVertical: 11, paddingHorizontal: 4 },
  round: { width: 44, height: 44, borderRadius: 22, alignItems: 'center', justifyContent: 'center' },
});
