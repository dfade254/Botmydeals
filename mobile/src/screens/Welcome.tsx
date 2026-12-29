import { useEffect, useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import brand from '../../brand.json';
import { CATALOG, STARTERS } from '../lib/catalog';
import { recommend } from '../lib/fit';
import { formatBytes, formatMemory, percent } from '../lib/format';
import { useApp } from '../store';
import { c } from '../theme';
import { tell } from '../dialogs';
import { Bar, Button, Card, Icon, Logo, t } from '../ui';

function Row({ label, value, ok }: { label: string; value: string; ok: boolean }) {
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12, minHeight: 36 }}>
      <Text style={[t.soft, { flex: 1 }]}>{label}</Text>
      <Text style={t.label}>{value}</Text>
      <Icon name={ok ? 'check' : 'close'} size={18} color={ok ? c.good : c.bad} />
    </View>
  );
}

export function Welcome({ onDone }: { onDone: (tab: 'chats' | 'models') => void }) {
  const { device, downloads, installed, download, set } = useApp();
  const pick = recommend(STARTERS, device.totalMemory, device.freeStorage);
  const active = downloads[pick.id];
  const enough = device.freeStorage > pick.bytes * 1.1;
  const [waiting, setWaiting] = useState(false);
  const finish = (tab: 'chats' | 'models') => { set({ onboarded: true }); onDone(tab); };

  useEffect(() => {
    if (waiting && installed.some((m) => m.id === pick.id)) finish('chats');
  }, [waiting, installed]);

  const start = () => {
    const problem = download(pick);
    if (problem) tell('Not enough space', problem);
    else setWaiting(true);
  };

  return (
    <ScrollView contentContainerStyle={{ flexGrow: 1, padding: 24, gap: 24, justifyContent: 'center' }}>
      <View style={{ gap: 12 }}>
        <Logo />
        <Text style={t.title}>{brand.tagline}</Text>
        <Text style={[t.body, { color: c.soft }]}>
          Chat with an AI that runs on this phone. No account, and it works without internet once a model is downloaded.
        </Text>
      </View>

      <Card>
        <Row label="Phone" value={device.name} ok={device.supported} />
        <Row label="Memory" value={formatMemory(device.totalMemory)} ok={device.totalMemory > 1.7e9} />
        <Row label="Free space" value={formatBytes(device.freeStorage)} ok={enough} />
      </Card>

      {!device.supported ? (
        <Text style={t.error}>This phone has a 32-bit processor, which can’t run AI models. You’ll need a newer phone.</Text>
      ) : active ? (
        <Card>
          <Text style={t.head}>Downloading {pick.name}</Text>
          {active.status === 'failed' ? <Text style={t.error}>{active.error}</Text> : <Bar pct={percent(active.received, pick.bytes)} />}
          <Text style={t.soft}>{formatBytes(active.received)} of {formatBytes(pick.bytes)}. You can leave the app; it carries on.</Text>
          {active.status !== 'active' ? <Button title="Try again" onPress={() => void useApp.getState().resume(pick.id)} /> : null}
          <Button kind="quiet" title="Look around meanwhile" onPress={() => finish('models')} />
        </Card>
      ) : (
        <View style={{ gap: 12 }}>
          <View style={{ gap: 4 }}>
            <Text style={t.head}>{pick.name} suits this phone</Text>
            <Text style={t.soft}>{pick.note} It’s a {formatBytes(pick.bytes)} download, so use Wi-Fi.</Text>
          </View>
          <Button icon="down" title={`Download ${pick.name}`} onPress={start} />
          <Button kind="quiet" title={`See all ${CATALOG.length} suggestions`} onPress={() => finish('models')} />
        </View>
      )}
    </ScrollView>
  );
}
