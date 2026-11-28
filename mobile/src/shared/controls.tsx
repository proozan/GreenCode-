import { Pressable, Text, type StyleProp, type ViewStyle } from 'react-native';
import Svg, { Path } from 'react-native-svg';
import { palette } from './styles';

const paths = {
  status: 'M6 3h12a3 3 0 0 1 3 3v12a3 3 0 0 1-3 3H6a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3Zm6 5v8m-4-4h8',
  map: 'M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 1 1 16 0ZM15 10a3 3 0 1 0-6 0 3 3 0 0 0 6 0Z',
  reports: 'M3 20V12h4v8H3Zm7 0V8h4v12h-4Zm7 0V4h4v16h-4Z',
  routes: 'M7 6v12m2-8 8-4m-8 8 8 4M9 4a2 2 0 1 0-4 0 2 2 0 0 0 4 0Zm0 16a2 2 0 1 0-4 0 2 2 0 0 0 4 0ZM21 5a2 2 0 1 0-4 0 2 2 0 0 0 4 0Zm0 14a2 2 0 1 0-4 0 2 2 0 0 0 4 0Z',
  bin: 'M3 6h18M8 6l1-3h6l1 3M5 6l2 15h10l2-15',
  check: 'm4 12 5 5L20 6',
  center: 'M12 2v4m0 12v4M2 12h4m12 0h4m-3 0a7 7 0 1 0-14 0 7 7 0 0 0 14 0Zm-5 0a2 2 0 1 0-4 0 2 2 0 0 0 4 0Z',
};

export function Icon({ name, color, size = 22 }: { name: keyof typeof paths; color: string; size?: number }) {
  return <Svg width={size} height={size} viewBox="0 0 24 24"><Path d={paths[name]} fill="none"
    stroke={color} strokeWidth={1.9} strokeLinecap="round" strokeLinejoin="round" /></Svg>;
}

export function Choice({ title, selected, color = palette.green, outlined, disabled, accessibilityLabel, onPress, style }: {
  title: string; selected?: boolean; color?: string; outlined?: boolean; disabled?: boolean;
  accessibilityLabel?: string; onPress: () => void; style?: StyleProp<ViewStyle>;
}) {
  const light = outlined && !selected;
  return <Pressable accessibilityRole="button" accessibilityLabel={accessibilityLabel ?? title}
    accessibilityState={{ selected, disabled }} disabled={disabled} onPress={onPress}
    style={({ pressed }) => [{
      minHeight: 38, justifyContent: 'center', alignItems: 'center', borderRadius: 10, paddingHorizontal: 10,
      backgroundColor: light ? palette.paper : color, borderColor: light ? palette.line : color,
      borderWidth: 1, opacity: disabled ? 0.5 : pressed ? 0.8 : 1,
    }, style]}>
    <Text style={{ color: light ? palette.ink : '#FFF', fontSize: 14, fontWeight: '700', textAlign: 'center' }}>{title}</Text>
  </Pressable>;
}
