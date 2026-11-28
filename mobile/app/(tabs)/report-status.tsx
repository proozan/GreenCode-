import { Choice, Icon } from '../../src/shared/controls';
import { neighborhoodId } from '../../src/shared/campus';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useState } from 'react';
import { Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { mobileApi } from '../../src/shared/api';
import { fillLevels, statusLevels, type FillLevel } from '../../src/shared/statusLevels';
import { ui, palette } from '../../src/shared/styles';
import { previewMode } from '../../src/shared/preview';
import { useAppStore } from '../../src/store/useAppStore';

const fillColors = { 1: '#E7F4DF', 2: '#D4EDC4', 3: '#FFF0C9', 4: '#FADDC6', 5: '#FBD7D7' };

export default function ReportStatusScreen() {
  const queryClient = useQueryClient();
  const setActiveRoute = useAppStore((state) => state.setActiveRoute);
  const [note, setNote] = useState('');
  const [selectedId, setSelectedId] = useState('');
  const [notice, setNotice] = useState('');
  const containers = useQuery({
    queryKey: ['containers', neighborhoodId],
    queryFn: ({ signal }) => mobileApi.listContainers({ neighborhood_id: neighborhoodId }, signal),
    retry: false,
  });
  const selected = containers.data?.find((item) => item.id === selectedId) ?? containers.data?.[0];
  const measurement = useMutation({
    mutationFn: ({ id, level }: { id: string; level: FillLevel }) =>
      mobileApi.createMeasurement(id, level, note.trim() || undefined),
    onSuccess: () => {
      setNotice('Doluluk bildirimi kaydedildi.');
      setNote('');
      setActiveRoute(null);
      return Promise.all([
        queryClient.invalidateQueries({ queryKey: ['containers'] }),
        queryClient.invalidateQueries({ queryKey: ['reports'] }),
      ]);
    },
  });
  return (
    <ScrollView contentContainerStyle={ui.screen}
      keyboardShouldPersistTaps="handled">
      <Text style={ui.title}>Doluluk bildir</Text>
      {previewMode && <Text style={ui.caption}>Örnek veri · Beşyol / İAÜ T Blok</Text>}
      {containers.isPending && <Text>Konteynerler yükleniyor…</Text>}
      {containers.isError && <>
        <Text>{containers.error.message}</Text>
        <Choice title="Tekrar dene" onPress={() => void containers.refetch()} />
      </>}
      {containers.data?.length === 0 && <Text>Bu mahallede konteyner bulunamadı.</Text>}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 9 }}>
      {containers.data?.map((item) => (
        <Choice style={{ width: '31.5%', minHeight: 40 }} key={item.id} title={item.code} disabled={measurement.isPending}
          color={selected?.id === item.id ? '#15803D' : '#475569'}
          onPress={() => { setSelectedId(item.id); setNote(''); setNotice(''); measurement.reset(); }} />
      ))}
      </View>
      {selected && <View style={ui.card}>
        <Text style={ui.subtitle}>Konteyner {selected.code}</Text>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
          <Text style={{ fontWeight: '800', fontSize: 16 }}>Son durum</Text>
          <Text style={{ backgroundColor: selected.last_fill_level ? fillColors[selected.last_fill_level] : palette.mist,
            color: palette.green, overflow: 'hidden', borderRadius: 12, paddingHorizontal: 12, paddingVertical: 5, fontWeight: '800' }}>
            {selected.last_fill_level ? statusLevels[selected.last_fill_level].title : 'Ölçüm yok'}
          </Text>
        </View>
        <TextInput accessibilityLabel="Not" placeholder="Not (isteğe bağlı)" style={ui.input}
          maxLength={1000} editable={!measurement.isPending} value={note} onChangeText={setNote} />
        {fillLevels.map((level) => {
          const status = statusLevels[level];
          return (
            <Pressable key={level} accessibilityRole="button" disabled={measurement.isPending}
              onPress={() => { setNotice(''); measurement.mutate({ id: selected.id, level }); }}
              style={{ minHeight: 43, paddingHorizontal: 14, alignItems: 'center', flexDirection: 'row', gap: 14, backgroundColor: fillColors[level], borderRadius: 12, opacity: measurement.isPending ? 0.65 : 1 }}>
              <Icon name="bin" color={status.color} />
              <Text style={{ flex: 1, fontSize: 17, fontWeight: '800', color: palette.ink }}>
                {status.title}
              </Text>
              {selected.last_fill_level === level && <Icon name="check" color={status.color} />}
            </Pressable>
          );
        })}
      </View>}
      {measurement.isPending && <Text>Bildirim kaydediliyor…</Text>}
      {measurement.isError && <Text accessibilityLiveRegion="polite">{measurement.error.message}</Text>}
      {!!notice && <Text accessibilityLiveRegion="polite">{notice}</Text>}
    </ScrollView>
  );
}
