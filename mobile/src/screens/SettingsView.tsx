import { useState } from 'react';
import { Linking, Platform, ScrollView, StyleSheet, Switch, Text, TextInput, View } from 'react-native';
import brand from '../../brand.json';
import { confirm } from '../dialogs';
import { useApp } from '../store';
import { c, radius } from '../theme';
import { Button, Card, Segments, t } from '../ui';

function Toggle({ title, detail, value, onChange }: { title: string; detail: string; value: boolean; onChange: (v: boolean) => void }) {
  return (
    <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={t.head}>{title}</Text>
        <Text style={t.soft}>{detail}</Text>
      </View>
      <Switch accessibilityLabel={title} value={value} onValueChange={onChange} trackColor={{ true: c.accent, false: c.line }} thumbColor={c.text} />
    </View>
  );
}

const STYLES = [{ id: '0.3', label: 'Precise' }, { id: '0.7', label: 'Balanced' }, { id: '1', label: 'Creative' }];

export function SettingsView() {
  const { settings, set, eraseAll } = useApp();
  const [instructions, setInstructions] = useState(settings.instructions);
  return (
    <ScrollView contentContainerStyle={{ padding: 20, paddingTop: 12, gap: 14, paddingBottom: 32 }} keyboardShouldPersistTaps="handled" automaticallyAdjustKeyboardInsets>
      <Text style={t.title} accessibilityRole="header">Settings</Text>
      <Card>
        <Text style={t.head}>Instructions</Text>
        <Text style={t.soft}>Followed in every chat. Say who you are or how you like answers.</Text>
        <TextInput multiline value={instructions} onChangeText={setInstructions} onBlur={() => set({ instructions })} accessibilityLabel="Instructions" style={s.area} />
      </Card>
      <Card>
        <Text style={t.head}>Answer style</Text>
        <Segments value={String(settings.temperature)} options={STYLES} onChange={(v) => set({ temperature: Number(v) })} />
      </Card>
      <Card>
        <Toggle title="Think first" detail="Better on hard questions, but much slower. Only some models can." value={settings.thinking} onChange={(thinking) => set({ thinking })} />
      </Card>
      {Platform.OS === 'android' ? (
        <Card>
          <Toggle title="Use the graphics chip" detail="Can be faster on recent Snapdragon phones. Turn it off if answers look wrong or the app closes." value={settings.useGpu} onChange={(useGpu) => set({ useGpu })} />
        </Card>
      ) : null}
      <Card>
        <Text style={t.head}>Your privacy</Text>
        <Text style={t.soft}>
          Your chats and pictures stay on this phone. The app goes online only when you search for or download a model, and then Hugging Face, which hosts them, can see your search and IP address.
        </Text>
        {brand.privacyUrl ? <Button kind="quiet" title="Privacy policy" onPress={() => void Linking.openURL(brand.privacyUrl)} /> : null}
        <Button kind="danger" icon="trash" title="Erase everything" onPress={() =>
          confirm('Erase everything?', 'This deletes all chats, pictures, models and settings from this phone. It can’t be undone.', 'Erase', () => void eraseAll())} />
      </Card>
      <Text style={t.soft}>
        {brand.name} runs on open-source software: llama.cpp and llama.rn (MIT), React Native ExecuTorch (MIT) and Expo (MIT).
      </Text>
    </ScrollView>
  );
}

const s = StyleSheet.create({
  area: { color: c.text, fontSize: 16, lineHeight: 22, minHeight: 88, textAlignVertical: 'top', backgroundColor: c.raised, borderRadius: radius.m, padding: 12 },
});
