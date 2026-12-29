import { Text, View } from 'react-native';
import { FIT_LABEL, fitFor } from './lib/fit';
import { formatBytes, percent } from './lib/format';
import type { ModelFile } from './lib/types';
import { confirm, tell } from './dialogs';
import { useApp } from './store';
import { c } from './theme';
import { Bar, Button, Card, Icon, IconButton, t } from './ui';

const FIT_COLOR = { fits: c.good, tight: c.warn, 'too-big': c.bad, unknown: c.soft };

export function ModelRow({ model }: { model: ModelFile }) {
  const app = useApp();
  const download = app.downloads[model.id];
  const installed = app.installed.some((m) => m.id === model.id);
  const active = installed && app.settings.activeModelId === model.id;
  const fit = fitFor(model.bytes, app.device.totalMemory);

  const start = () => {
    const problem = app.download(model);
    if (problem) tell('Not enough space', problem);
  };

  return (
    <Card style={active && { borderWidth: 1.5, borderColor: c.accent }}>
      <View style={{ flexDirection: 'row', gap: 8, alignItems: 'flex-start' }}>
        <View style={{ flex: 1, gap: 3 }}>
          <Text style={t.head}>{model.name}</Text>
          {model.note ? <Text style={t.soft}>{model.note}</Text> : null}
          <Text style={t.soft}>{[formatBytes(model.bytes), model.license].filter(Boolean).join(' · ')}</Text>
          <Text style={[t.label, { color: FIT_COLOR[fit] }]}>{FIT_LABEL[fit]}</Text>
        </View>
        {installed ? (
          <IconButton name="trash" label={`Delete ${model.name}`} color={c.soft}
            onPress={() => confirm(`Delete ${model.name}?`, `This frees ${formatBytes(model.bytes)}. Your chats stay.`, 'Delete', () => void app.removeModel(model.id))} />
        ) : null}
      </View>

      {download ? (
        <View style={{ gap: 8 }}>
          {download.status === 'failed' ? <Text style={t.error}>{download.error}</Text> : (
            <>
              <Bar pct={percent(download.received, model.bytes)} />
              <Text style={t.soft}>
                {download.status === 'paused' ? 'Paused · ' : ''}{formatBytes(download.received)} of {formatBytes(model.bytes)}
              </Text>
            </>
          )}
          <View style={{ flexDirection: 'row', gap: 8 }}>
            {download.status === 'active'
              ? <Button kind="quiet" icon="pause" title="Pause" style={{ flex: 1 }} onPress={() => void app.pause(model.id)} />
              : <Button kind="quiet" icon="play" title={download.status === 'failed' ? 'Try again' : 'Resume'} style={{ flex: 1 }} onPress={() => void app.resume(model.id)} />}
            <Button kind="quiet" icon="close" title="Cancel" style={{ flex: 1 }} onPress={() => void app.cancel(model.id)} />
          </View>
        </View>
      ) : active ? (
        <View style={{ flexDirection: 'row', gap: 6, alignItems: 'center' }}>
          <Icon name="check" size={18} color={c.accent} />
          <Text style={[t.label, { color: c.accent }]}>Answering your chats</Text>
        </View>
      ) : installed ? (
        <Button kind="quiet" title="Use this model" onPress={() => app.set({ activeModelId: model.id })} />
      ) : (
        <Button kind="quiet" icon="down" title="Download" disabled={fit === 'too-big'} onPress={start} />
      )}
    </Card>
  );
}
