import { useEffect, useMemo, useState } from 'react';
import { ActivityIndicator, FlatList, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { CATALOG } from '../lib/catalog';
import { fitFor } from '../lib/fit';
import { formatBytes, formatMemory } from '../lib/format';
import { bestFile, listFiles, searchModels, type HubModel } from '../lib/hub';
import type { ModelFile } from '../lib/types';
import { PAINTER } from '../platform/painter';
import { confirm } from '../dialogs';
import { ModelRow } from '../ModelRow';
import { useApp } from '../store';
import { c, radius } from '../theme';
import { Bar, Button, Card, IconButton, Segments, t } from '../ui';

const message = (e: unknown) => (e instanceof Error ? e.message : 'Something went wrong. Try again.');

/** One repository from a search: shows the best version for this phone, and the rest on request. */
function Result({ hub }: { hub: HubModel }) {
  const memory = useApp((s) => s.device.totalMemory);
  const [open, setOpen] = useState(false);
  const [all, setAll] = useState(false);
  const [files, setFiles] = useState<ModelFile[] | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!open || files) return;
    const abort = new AbortController();
    setError('');
    listFiles(hub.repo, abort.signal).then(setFiles, (e) => { if (!abort.signal.aborted) setError(message(e)); });
    return () => abort.abort();
  }, [open]);

  const usable = files?.filter((f) => fitFor(f.bytes, memory) !== 'too-big') ?? [];
  const best = bestFile(usable);
  const shown = all ? files ?? [] : best ? [best] : [];
  return (
    <View style={{ gap: 8 }}>
      <Pressable accessibilityRole="button" accessibilityState={{ expanded: open }} onPress={() => setOpen(!open)} style={({ pressed }) => [s.result, pressed && { opacity: 0.6 }]}>
        <Text style={t.head}>{hub.name}</Text>
        <Text style={t.soft}>by {hub.author} · {hub.downloads.toLocaleString()} downloads</Text>
      </Pressable>
      {open && !files && !error ? <ActivityIndicator color={c.accent} /> : null}
      {open && error ? <Text style={t.error}>{error}</Text> : null}
      {open && files && !best ? <Text style={t.soft}>{files.length ? 'Every version of this model is too big for this phone.' : 'There’s no chat model here that this app can use.'}</Text> : null}
      {open ? shown.map((f) => <ModelRow key={f.id} model={f} />) : null}
      {open && files && files.length > 1 ? <Button kind="quiet" title={all ? 'Show fewer' : `Show all ${files.length} versions`} onPress={() => setAll(!all)} /> : null}
    </View>
  );
}

function ChatModels() {
  const { installed, downloads, device } = useApp();
  const [query, setQuery] = useState('');
  const [results, setResults] = useState<HubModel[] | null>(null);
  const [error, setError] = useState('');
  const q = query.trim();

  useEffect(() => {
    setResults(null);
    setError('');
    if (q.length < 2) return;
    const abort = new AbortController();
    const timer = setTimeout(() => {
      searchModels(q, abort.signal).then(setResults, (e) => { if (!abort.signal.aborted) setError(message(e)); });
    }, 450);
    return () => { clearTimeout(timer); abort.abort(); };
  }, [q]);

  const mine = useMemo(() => {
    const byId = new Map<string, ModelFile>();
    for (const m of [...Object.values(downloads).map((d) => d.model), ...installed]) byId.set(m.id, m);
    return [...byId.values()];
  }, [installed, downloads]);
  const suggestions = CATALOG.filter((m) => !mine.some((x) => x.id === m.id));

  return (
    <>
      <View style={{ paddingHorizontal: 20, paddingBottom: 12 }}>
        <View style={s.search}>
          <TextInput value={query} onChangeText={setQuery} placeholder="Search Hugging Face" placeholderTextColor={c.soft} accessibilityLabel="Search models"
            autoCapitalize="none" autoCorrect={false} returnKeyType="search" style={s.searchInput} />
          {query ? <IconButton name="close" label="Clear search" color={c.soft} onPress={() => setQuery('')} /> : null}
        </View>
      </View>
      {q.length >= 2 ? (
        <FlatList
          data={results ?? []} keyExtractor={(m) => m.repo} keyboardShouldPersistTaps="handled" contentContainerStyle={s.list}
          ListHeaderComponent={results?.length ? <Text style={t.soft}>These come from the public, so quality and content vary. Check a model’s licence before using it for business.</Text> : undefined}
          ListEmptyComponent={error ? <Text style={t.error}>{error}</Text> : results ? <Text style={t.soft}>No models found for “{q}”.</Text> : <ActivityIndicator color={c.accent} />}
          renderItem={({ item }) => <Result hub={item} />}
        />
      ) : (
        <ScrollView contentContainerStyle={s.list} keyboardShouldPersistTaps="handled">
          {mine.length ? <Text style={t.head}>On this phone</Text> : null}
          {mine.map((m) => <ModelRow key={m.id} model={m} />)}
          {suggestions.length ? <Text style={t.head}>Suggested for {formatMemory(device.totalMemory)} of memory</Text> : null}
          {[...suggestions].sort((a, b) => Number(fitFor(a.bytes, device.totalMemory) === 'too-big') - Number(fitFor(b.bytes, device.totalMemory) === 'too-big'))
            .map((m) => <ModelRow key={m.id} model={m} />)}
        </ScrollView>
      )}
    </>
  );
}

function PictureModel() {
  const { painter, downloadPainter, cancelPainter, removePainter, device } = useApp();
  const small = device.totalMemory > 0 && device.totalMemory < 3.5 * 1024 ** 3;
  return (
    <ScrollView contentContainerStyle={s.list}>
      <Card>
        <Text style={t.head}>{PAINTER.name}</Text>
        <Text style={t.soft}>Makes one 512 × 512 picture at a time from a description. Tap the picture button beside the message box to use it.</Text>
        <Text style={t.soft}>{formatBytes(PAINTER.bytes)} · {PAINTER.license}, which bans harmful and illegal uses</Text>
        {small ? <Text style={[t.label, { color: c.warn }]}>May not run: this phone is short on memory</Text> : null}
        {painter.error ? <Text style={t.error}>{painter.error}</Text> : null}
        {painter.progress !== null ? (
          <>
            <Bar pct={Math.floor(painter.progress * 100)} />
            <Text style={t.soft}>{Math.floor(painter.progress * 100)}% downloaded</Text>
            <Button kind="quiet" icon="pause" title="Stop for now" onPress={cancelPainter} />
          </>
        ) : painter.installed ? (
          <Button kind="danger" icon="trash" title="Delete" onPress={() => confirm('Delete the picture model?', `This frees ${formatBytes(PAINTER.bytes)}. Your pictures stay.`, 'Delete', () => void removePainter())} />
        ) : (
          <Button kind="quiet" icon="down" title="Download" onPress={() => void downloadPainter()} />
        )}
      </Card>
    </ScrollView>
  );
}

export function Models() {
  const [tab, setTab] = useState<'chat' | 'pictures'>('chat');
  return (
    <View style={{ flex: 1 }}>
      <View style={{ paddingHorizontal: 20, paddingTop: 12, paddingBottom: 12, gap: 14 }}>
        <Text style={t.title} accessibilityRole="header">Models</Text>
        <Segments value={tab} onChange={setTab} options={[{ id: 'chat', label: 'Chat' }, { id: 'pictures', label: 'Pictures' }]} />
      </View>
      {tab === 'chat' ? <ChatModels /> : <PictureModel />}
    </View>
  );
}

const s = StyleSheet.create({
  list: { paddingHorizontal: 20, paddingBottom: 32, gap: 12 },
  search: { flexDirection: 'row', alignItems: 'center', backgroundColor: c.card, borderRadius: radius.m, minHeight: 48, paddingLeft: 14 },
  searchInput: { flex: 1, color: c.text, fontSize: 16, minHeight: 48 },
  result: { backgroundColor: c.card, borderRadius: radius.m, padding: 14, gap: 2 },
});
