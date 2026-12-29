import { StatusBar } from 'expo-status-bar';
import { useEffect, useState } from 'react';
import { AppState, BackHandler, Platform, Pressable, StyleSheet, Text, View } from 'react-native';
import { SafeAreaProvider, SafeAreaView } from 'react-native-safe-area-context';
import { Chats } from './screens/Chats';
import { ChatView } from './screens/ChatView';
import { Models } from './screens/Models';
import { SettingsView } from './screens/SettingsView';
import { Welcome } from './screens/Welcome';
import { useApp } from './store';
import { c } from './theme';
import { Icon, t, type IconName } from './ui';

type Tab = 'chats' | 'models' | 'settings';
const TABS: { id: Tab; label: string; icon: IconName }[] = [
  { id: 'chats', label: 'Chats', icon: 'chat' },
  { id: 'models', label: 'Models', icon: 'chip' },
  { id: 'settings', label: 'Settings', icon: 'sliders' },
];

export default function App() {
  const ready = useApp((s) => s.ready);
  const onboarded = useApp((s) => s.settings.onboarded);
  const start = useApp((s) => s.start);
  const [tab, setTab] = useState<Tab>('chats');
  /** undefined: no chat open. null: a new chat with nothing in it yet. */
  const [chat, setChat] = useState<string | null | undefined>(undefined);

  useEffect(start, [start]);
  useEffect(() => {
    // iPhones end apps that keep using the graphics chip in the background.
    if (Platform.OS !== 'ios') return;
    const sub = AppState.addEventListener('change', (state) => { if (state === 'background' && useApp.getState().busy) useApp.getState().stop(); });
    return () => sub.remove();
  }, []);
  useEffect(() => {
    if (Platform.OS !== 'android') return;
    const sub = BackHandler.addEventListener('hardwareBackPress', () => {
      if (chat !== undefined) setChat(undefined);
      else if (tab !== 'chats') setTab('chats');
      else return false;
      return true;
    });
    return () => sub.remove();
  }, [chat, tab]);

  let screen = null;
  if (ready && !onboarded) screen = <Welcome onDone={(where) => { setTab(where); setChat(where === 'chats' ? null : undefined); }} />;
  else if (ready && chat !== undefined) {
    screen = <ChatView id={chat} onOpen={setChat} onBack={() => setChat(undefined)} goModels={() => { setChat(undefined); setTab('models'); }} />;
  } else if (ready) {
    screen = (
      <>
        <View style={{ flex: 1 }}>
          {tab === 'chats' ? <Chats open={setChat} /> : tab === 'models' ? <Models /> : <SettingsView />}
        </View>
        <View style={s.tabs} accessibilityRole="tablist">
          {TABS.map((x) => (
            <Pressable key={x.id} accessibilityRole="tab" accessibilityState={{ selected: tab === x.id }} onPress={() => setTab(x.id)} style={s.tab}>
              <Icon name={x.icon} color={tab === x.id ? c.accent : c.soft} />
              <Text style={[t.label, { fontSize: 13, color: tab === x.id ? c.text : c.soft }]}>{x.label}</Text>
            </Pressable>
          ))}
        </View>
      </>
    );
  }

  return (
    <SafeAreaProvider>
      <StatusBar style="light" />
      <SafeAreaView style={{ flex: 1, backgroundColor: c.bg }}>{screen}</SafeAreaView>
    </SafeAreaProvider>
  );
}

const s = StyleSheet.create({
  tabs: { flexDirection: 'row', borderTopWidth: 1, borderTopColor: c.card, paddingTop: 6 },
  tab: { flex: 1, minHeight: 52, alignItems: 'center', justifyContent: 'center', gap: 3 },
});
