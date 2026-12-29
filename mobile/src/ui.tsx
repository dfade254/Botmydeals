import type { ReactNode } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View, type StyleProp, type ViewStyle } from 'react-native';
import Svg, { Circle, Path, Rect } from 'react-native-svg';
import { c, radius } from './theme';

const ICONS = {
  chat: ['M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2h-7l-5 4v-4H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z'],
  chip: ['M7 7h10v10H7z', 'M10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4'],
  sliders: ['M4 7h9M17 7h3M4 17h3M11 17h9', 'M15 5v4M9 15v4'],
  back: ['M15 5l-7 7 7 7'],
  send: ['M12 19V5M6 11l6-6 6 6'],
  down: ['M12 4v11M7 11l5 5 5-5M5 20h14'],
  trash: ['M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13'],
  plus: ['M12 5v14M5 12h14'],
  picture: ['M4 5h16v14H4z', 'M4 16l5-5 4 4 3-3 4 4'],
  check: ['M5 12.5l4.5 4.5L19 7.5'],
  close: ['M6 6l12 12M18 6L6 18'],
  pause: ['M9 5v14M15 5v14'],
  play: ['M8 5l11 7-11 7z'],
  retry: ['M20 11a8 8 0 1 0-2 6M20 5v6h-6'],
  copy: ['M9 9h11v11H9z', 'M5 15H4V4h11v1'],
  flag: ['M5 21V4h13l-3 4.5L18 13H5'],
} as const;
export type IconName = keyof typeof ICONS;

export function Icon({ name, size = 22, color = c.text }: { name: IconName; size?: number; color?: string }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke={color} strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round">
      {ICONS[name].map((d) => <Path key={d} d={d} />)}
    </Svg>
  );
}

export function Logo({ size = 72 }: { size?: number }) {
  return (
    <Svg width={size} height={size} viewBox="0 0 96 96">
      <Rect x={12} y={34} width={72} height={48} rx={14} fill={c.accent} />
      <Path d="M20 26a12 12 0 0 1 12-12h32a12 12 0 0 1 12 12v1H20z" fill="#C9794A" />
      <Circle cx={34} cy={58} r={5} fill={c.onAccent} />
      <Circle cx={48} cy={58} r={5} fill={c.onAccent} />
      <Circle cx={62} cy={58} r={5} fill={c.onAccent} />
    </Svg>
  );
}

type ButtonProps = {
  title: string; onPress: () => void; kind?: 'main' | 'quiet' | 'danger'; icon?: IconName; disabled?: boolean; busy?: boolean; style?: StyleProp<ViewStyle>;
};
export function Button({ title, onPress, kind = 'main', icon, disabled, busy, style }: ButtonProps) {
  const color = kind === 'main' ? c.onAccent : kind === 'danger' ? c.bad : c.text;
  return (
    <Pressable
      accessibilityRole="button" accessibilityState={{ disabled: !!disabled, busy: !!busy }} disabled={disabled || busy} onPress={onPress}
      style={({ pressed }) => [s.button, kind === 'main' ? s.main : s.quiet, (pressed || disabled) && { opacity: 0.6 }, style]}
    >
      {busy ? <ActivityIndicator color={color} /> : icon ? <Icon name={icon} size={18} color={color} /> : null}
      <Text style={[s.buttonText, { color }]}>{title}</Text>
    </Pressable>
  );
}

export function IconButton({ name, label, onPress, color, disabled }: { name: IconName; label: string; onPress: () => void; color?: string; disabled?: boolean }) {
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={label} disabled={disabled} onPress={onPress} style={({ pressed }) => [s.iconButton, (pressed || disabled) && { opacity: 0.5 }]}>
      <Icon name={name} color={color} />
    </Pressable>
  );
}

export function Card({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  return <View style={[s.card, style]}>{children}</View>;
}

export function Bar({ pct }: { pct: number }) {
  return (
    <View style={s.track} accessibilityRole="progressbar" accessibilityValue={{ min: 0, max: 100, now: pct }}>
      <View style={[s.fill, { width: `${pct}%` }]} />
    </View>
  );
}

export function Segments<T extends string>({ value, options, onChange }: { value: T; options: { id: T; label: string }[]; onChange: (v: T) => void }) {
  return (
    <View style={s.segments} accessibilityRole="tablist">
      {options.map((o) => (
        <Pressable key={o.id} accessibilityRole="tab" accessibilityState={{ selected: o.id === value }} onPress={() => onChange(o.id)} style={[s.segment, o.id === value && s.segmentOn]}>
          <Text style={[t.label, { color: o.id === value ? c.text : c.soft }]}>{o.label}</Text>
        </Pressable>
      ))}
    </View>
  );
}

export const t = StyleSheet.create({
  title: { color: c.text, fontSize: 28, fontWeight: '700', letterSpacing: -0.5 },
  head: { color: c.text, fontSize: 17, fontWeight: '600' },
  body: { color: c.text, fontSize: 16, lineHeight: 23 },
  soft: { color: c.soft, fontSize: 14, lineHeight: 20 },
  label: { color: c.text, fontSize: 14, fontWeight: '600' },
  error: { color: c.bad, fontSize: 14, lineHeight: 20 },
});

const s = StyleSheet.create({
  button: { minHeight: 48, borderRadius: radius.m, paddingHorizontal: 18, flexDirection: 'row', gap: 8, alignItems: 'center', justifyContent: 'center' },
  main: { backgroundColor: c.accent },
  quiet: { backgroundColor: c.raised },
  buttonText: { fontSize: 16, fontWeight: '600' },
  iconButton: { width: 44, height: 44, alignItems: 'center', justifyContent: 'center', borderRadius: radius.m },
  card: { backgroundColor: c.card, borderRadius: radius.l, padding: 16, gap: 10 },
  track: { height: 6, borderRadius: 3, backgroundColor: c.line, overflow: 'hidden' },
  fill: { height: 6, borderRadius: 3, backgroundColor: c.accent },
  segments: { flexDirection: 'row', backgroundColor: c.card, borderRadius: radius.m, padding: 4 },
  segment: { flex: 1, minHeight: 44, alignItems: 'center', justifyContent: 'center', borderRadius: 10 },
  segmentOn: { backgroundColor: c.raised },
});
