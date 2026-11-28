import { useState } from 'react';
import { Button, Text, TextInput } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { supabase } from '../../src/shared/supabase';
import { ui } from '../../src/shared/styles';

export default function LoginScreen() {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [signUp, setSignUp] = useState(false);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState('');

  async function submit() {
    if (!supabase || pending) return;
    setPending(true);
    setMessage('');
    try {
      const credentials = { email: email.trim(), password };
      const { data, error } = signUp
        ? await supabase.auth.signUp(credentials)
        : await supabase.auth.signInWithPassword(credentials);
      if (error) throw error;
      if (signUp && !data.session) {
        setMessage('E-posta adresinizi doğruladıktan sonra giriş yapabilirsiniz.');
        setSignUp(false);
      }
    } catch (error) {
      setMessage(error instanceof Error ? error.message : 'İşlem tamamlanamadı.');
    } finally {
      setPending(false);
    }
  }

  return (
    <SafeAreaView style={[ui.screen, { justifyContent: 'center' }]}>
      <Text style={ui.title}>ECO_ROUTE</Text>
      <Text style={ui.subtitle}>{signUp ? 'Hesap oluştur' : 'Giriş yap'}</Text>
      <TextInput accessibilityLabel="E-posta" placeholder="E-posta" style={ui.input}
        autoCapitalize="none" autoComplete="email" keyboardType="email-address"
        value={email} onChangeText={setEmail} />
      <TextInput accessibilityLabel="Şifre" placeholder="Şifre" style={ui.input}
        autoComplete={signUp ? 'new-password' : 'current-password'} secureTextEntry
        value={password} onChangeText={setPassword} />
      {!supabase && <Text>Supabase URL ve anon anahtarını mobil .env dosyasına ekleyin.</Text>}
      {!!message && <Text accessibilityLiveRegion="polite">{message}</Text>}
      <Button title={pending ? 'Bekleyin…' : signUp ? 'Kayıt ol' : 'Giriş yap'}
        disabled={!supabase || pending || !email.trim() || !password} onPress={submit} />
      <Button title={signUp ? 'Giriş ekranına dön' : 'Yeni hesap oluştur'}
        disabled={pending} onPress={() => { setSignUp(!signUp); setMessage(''); }} />
    </SafeAreaView>
  );
}
