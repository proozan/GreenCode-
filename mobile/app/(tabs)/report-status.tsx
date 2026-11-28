import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { Button, Modal, Pressable, ScrollView, Text, TextInput } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { getLocation, getNearbyBounds, nearestContainer } from '../../src/features/status-entry/location';
import { mobileApi } from '../../src/shared/api';
import { fillLevels, statusLevels, type FillLevel } from '../../src/shared/statusLevels';
import { ui } from '../../src/shared/styles';
import { supabase } from '../../src/shared/supabase';
import { useAppStore } from '../../src/store/useAppStore';

export default function ReportStatusScreen() {
  const queryClient = useQueryClient();
  const neighborhoodId = useAppStore((state) => state.neighborhoodId);
  const setNeighborhoodId = useAppStore((state) => state.setNeighborhoodId);
  const [adding, setAdding] = useState(false);
  const [code, setCode] = useState('');
  const [capacity, setCapacity] = useState('800');
  const [note, setNote] = useState('');
  const [selectedCode, setSelectedCode] = useState('');
  const [notice, setNotice] = useState('');
  const [signingOut, setSigningOut] = useState(false);
  const location = useQuery({ queryKey: ['location'], queryFn: getLocation, retry: false, staleTime: Infinity });
  const position = location.isError ? undefined : location.data;
  const nearby = useQuery({
    queryKey: ['containers', position],
    queryFn: ({ signal }) => position ? mobileApi.listContainers(getNearbyBounds(position), signal) : [],
    enabled: !!position,
    retry: false,
  });
  const containers = nearby.data ?? [];
  const selected = containers.find((container) => container.code === selectedCode) ??
    (position && nearestContainer(position, containers));
  const selectedNeighborhood = selected?.neighborhood_id;
  useEffect(() => {
    if (selectedNeighborhood) setNeighborhoodId(selectedNeighborhood);
  }, [selectedNeighborhood, setNeighborhoodId]);

  const measurement = useMutation({
    mutationFn: ({ id, level }: { id: string; level: FillLevel }) =>
      mobileApi.createMeasurement(id, level, note.trim() || undefined),
    onSuccess: () => {
      setNotice('Doluluk bildirimi kaydedildi.');
      setNote('');
      return queryClient.invalidateQueries({ queryKey: ['containers'] });
    },
  });
  const create = useMutation({
    mutationFn: async () => {
      if (!position) throw new Error('Önce konumunuzu alın.');
      await mobileApi.createContainer({
        ...position, code: code.trim(), neighborhood_id: neighborhoodId.trim(),
        capacity_liters: Number(capacity),
      });
    },
    onSuccess: () => {
      setSelectedCode(code.trim());
      setAdding(false);
      setNotice('Konteyner eklendi.');
      return queryClient.invalidateQueries({ queryKey: ['containers'] });
    },
  });

  const busy = measurement.isPending || create.isPending || signingOut;
  const awaitingLocation = location.isFetching || nearby.isFetching;
  const validNeighborhood = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(neighborhoodId.trim());
  const validCapacity = Number.isSafeInteger(Number(capacity)) && Number(capacity) > 0;

  async function signOut() {
    if (!supabase) return;
    setSigningOut(true);
    try {
      const { error } = await supabase.auth.signOut();
      if (error) throw error;
    } catch (error) {
      setNotice(error instanceof Error ? error.message : 'Çıkış yapılamadı.');
    } finally {
      setSigningOut(false);
    }
  }

  return (
    <ScrollView contentContainerStyle={[ui.screen, { flex: undefined, flexGrow: 1 }]}
      keyboardShouldPersistTaps="handled">
      <Text style={ui.title}>Doluluk bildir</Text>
      <Button title="Konumu yenile" disabled={busy || location.isFetching}
        onPress={() => { setSelectedCode(''); void location.refetch(); }} />
      {location.isFetching && <Text>Konum alınıyor…</Text>}
      {location.isError && <Text>{location.error.message}</Text>}
      {position && nearby.isFetching && <Text>Yakındaki konteynerler yükleniyor…</Text>}
      {position && nearby.isError && <>
        <Text>Konteynerler alınamadı. {nearby.error.message}</Text>
        <Button title="Listeyi tekrar yükle" onPress={() => void nearby.refetch()} />
      </>}
      {position && nearby.isSuccess && !selected && <Text>Yakında konteyner bulunamadı.</Text>}
      {selected && <>
        <Text style={ui.subtitle}>Konteyner {selected.code}</Text>
        <Text>Son durum {selected.last_fill_level ? statusLevels[selected.last_fill_level].title : 'Ölçüm yok'}</Text>
        <TextInput accessibilityLabel="Not" placeholder="Not (isteğe bağlı)" style={ui.input}
          editable={!busy} value={note} onChangeText={setNote} />
        {fillLevels.map((level) => {
          const status = statusLevels[level];
          return (
            <Pressable key={level} accessibilityRole="button" disabled={busy || awaitingLocation}
              onPress={() => { setNotice(''); measurement.mutate({ id: selected.id, level }); }}
              style={{ padding: 15, backgroundColor: status.color, borderRadius: 8, opacity: busy ? 0.65 : 1 }}>
              <Text style={{ fontSize: 17, fontWeight: '700', color: level >= 2 && level <= 4 ? '#15251A' : '#FFFFFF' }}>
                {status.title}
              </Text>
            </Pressable>
          );
        })}
      </>}
      {measurement.isPending && <Text>Bildirim kaydediliyor…</Text>}
      {measurement.isError && <Text accessibilityLiveRegion="polite">{measurement.error.message}</Text>}
      {!!notice && <Text accessibilityLiveRegion="polite">{notice}</Text>}
      <Button title="Yeni konteyner ekle" disabled={!position || busy || location.isFetching} onPress={() => {
        setCode('');
        setCapacity('800');
        create.reset();
        setNotice('');
        setAdding(true);
      }} />
      <Button title="Çıkış yap" disabled={busy} onPress={signOut} />
      <Modal visible={adding} animationType="slide" onRequestClose={() => {
        if (!create.isPending) setAdding(false);
      }}>
        <SafeAreaView style={ui.screen}>
          <Text style={ui.subtitle}>Yeni konteyner</Text>
          <Text>Şu anki GPS konumu kullanılacak.</Text>
          <TextInput accessibilityLabel="Mahalle kimliği" placeholder="Mahalle kimliği (UUID)"
            autoCapitalize="none" style={ui.input} value={neighborhoodId} onChangeText={setNeighborhoodId}
            editable={!create.isPending} />
          <TextInput accessibilityLabel="Konteyner kodu" placeholder="Konteyner kodu" style={ui.input}
            value={code} onChangeText={setCode} editable={!create.isPending} />
          <TextInput accessibilityLabel="Kapasite (litre)" placeholder="Kapasite (litre)" style={ui.input}
            keyboardType="number-pad" value={capacity} onChangeText={setCapacity} editable={!create.isPending} />
          {create.isError && <Text accessibilityLiveRegion="polite">{create.error.message}</Text>}
          <Button title={create.isPending ? 'Kaydediliyor…' : 'Konteyneri kaydet'}
            disabled={create.isPending || !validNeighborhood || !code.trim() || !validCapacity}
            onPress={() => create.mutate()} />
          <Button title="Vazgeç" disabled={create.isPending} onPress={() => setAdding(false)} />
        </SafeAreaView>
      </Modal>
    </ScrollView>
  );
}
