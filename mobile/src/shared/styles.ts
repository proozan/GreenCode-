import { StyleSheet } from 'react-native';

export const ui = StyleSheet.create({
  screen: { flex: 1, backgroundColor: '#F3F7F3', padding: 24, gap: 14 },
  title: { fontSize: 32, fontWeight: '800', color: '#143427' },
  subtitle: { fontSize: 19, fontWeight: '600', color: '#143427' },
  input: {
    minHeight: 48, paddingHorizontal: 12, color: '#143427', backgroundColor: '#FFFFFF',
    borderWidth: 1, borderColor: '#8FA79B', borderRadius: 8,
  },
});
