import { FlatList, Pressable, Text, View } from 'react-native';
import { ago } from '../lib/format';
import { confirm } from '../dialogs';
import { useApp } from '../store';
import { c, radius } from '../theme';
import { Button, IconButton, t } from '../ui';

export function Chats({ open }: { open: (id: string | null) => void }) {
  const chats = useApp((s) => s.chats);
  const removeChat = useApp((s) => s.removeChat);
  return (
    <View style={{ flex: 1 }}>
      <View style={{ paddingHorizontal: 20, paddingTop: 12, paddingBottom: 16, gap: 16 }}>
        <Text style={t.title} accessibilityRole="header">Chats</Text>
        <Button icon="plus" title="New chat" onPress={() => open(null)} />
      </View>
      <FlatList
        data={chats}
        keyExtractor={(x) => x.id}
        contentContainerStyle={{ paddingHorizontal: 12, paddingBottom: 24 }}
        ListEmptyComponent={<Text style={[t.soft, { paddingHorizontal: 8 }]}>Your chats will be listed here. They’re saved on this phone only.</Text>}
        renderItem={({ item }) => (
          <View style={{ flexDirection: 'row', alignItems: 'center' }}>
            <Pressable accessibilityRole="button" onPress={() => open(item.id)}
              style={({ pressed }) => ({ flex: 1, padding: 12, gap: 2, borderRadius: radius.m, backgroundColor: pressed ? c.card : 'transparent' })}>
              <Text numberOfLines={1} style={t.head}>{item.title}</Text>
              <Text style={t.soft}>{ago(item.updatedAt)}</Text>
            </Pressable>
            <IconButton name="trash" label={`Delete chat: ${item.title}`} color={c.soft}
              onPress={() => confirm('Delete this chat?', 'It can’t be brought back.', 'Delete', () => removeChat(item.id))} />
          </View>
        )}
      />
    </View>
  );
}
