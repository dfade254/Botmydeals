import { memo, useMemo } from 'react';
import { ScrollView, StyleSheet, Text, View } from 'react-native';
import { parseMarkdown, type Span } from './lib/md';
import { c, radius } from './theme';
import { t } from './ui';

const mono = { fontFamily: 'monospace', fontSize: 14 } as const;

function Spans({ spans }: { spans: Span[] }) {
  return spans.map((p, i) => (
    <Text key={i} style={[p.bold && { fontWeight: '700' }, p.italic && { fontStyle: 'italic' }, p.code && [mono, { backgroundColor: c.raised }]]}>{p.text}</Text>
  ));
}

export const Markdown = memo(function Markdown({ text }: { text: string }) {
  const blocks = useMemo(() => parseMarkdown(text), [text]);
  return (
    <View style={{ gap: 10 }}>
      {blocks.map((b, i) => {
        if (b.type === 'rule') return <View key={i} style={s.rule} />;
        if (b.type === 'code') {
          return (
            <ScrollView key={i} horizontal style={s.code} contentContainerStyle={{ padding: 12 }}>
              <Text selectable style={[mono, { color: c.text, lineHeight: 20 }]}>{b.text}</Text>
            </ScrollView>
          );
        }
        if (b.type === 'item') {
          return (
            <View key={i} style={[s.item, { marginLeft: b.depth * 16 }]}>
              <Text style={[t.body, { color: c.soft, minWidth: 18 }]}>{b.marker}</Text>
              <Text selectable style={[t.body, { flex: 1 }]}><Spans spans={b.spans} /></Text>
            </View>
          );
        }
        return (
          <Text key={i} selectable style={[b.type === 'heading' ? t.head : t.body, b.type === 'quote' && s.quote]}>
            <Spans spans={b.spans} />
          </Text>
        );
      })}
    </View>
  );
});

const s = StyleSheet.create({
  rule: { height: 1, backgroundColor: c.line, marginVertical: 4 },
  code: { backgroundColor: c.card, borderRadius: radius.m, flexGrow: 0 },
  item: { flexDirection: 'row', gap: 4 },
  quote: { color: c.soft, fontStyle: 'italic' },
});
