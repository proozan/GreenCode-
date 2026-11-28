import { StyleSheet } from 'react-native';

export const palette = {
  paper: '#F7F6F1',
  mist: '#F0F2EB',
  ink: '#101412',
  green: '#214637',
  slate: '#43515D',
  line: '#DDDDD5',
};

export const ui = StyleSheet.create({
  screen: { flexGrow: 1, backgroundColor: palette.paper, padding: 19, paddingBottom: 115, gap: 15 },
  title: { fontSize: 34, fontWeight: '800', color: palette.green, letterSpacing: -0.8 },
  subtitle: { fontSize: 20, fontWeight: '800', color: palette.ink },
  caption: { fontSize: 16, fontWeight: '600', color: palette.slate },
  card: { backgroundColor: '#FCFBF8', borderWidth: 1, borderColor: palette.line, borderRadius: 17, padding: 14, gap: 12 },
  input: {
    minHeight: 48, paddingHorizontal: 12, color: '#143427', backgroundColor: '#FFFFFF',
    borderWidth: 1, borderColor: '#BDBFB8', borderRadius: 12,
  },
});
