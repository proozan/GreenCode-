import { Choice, Icon } from '../../src/shared/controls';
import { neighborhoodId } from '../../src/shared/campus';
import { useQuery } from '@tanstack/react-query';
import { useState } from 'react';
import { ScrollView, Text, View } from 'react-native';
import { BarChart } from 'react-native-gifted-charts';
import { mobileApi } from '../../src/shared/api';
import { previewMode, weekdays } from '../../src/shared/preview';
import { palette, ui } from '../../src/shared/styles';
import type { DayOfWeek, ReportMonths } from '../../src/shared/types';

const periods = [1, 3, 6] as const;
const days = [1, 2, 3, 4, 5, 6, 0] as const;

export default function ReportsScreen() {
  const [months, setMonths] = useState<ReportMonths>(6);
  const [day, setDay] = useState<DayOfWeek>();
  const report = useQuery({
    queryKey: ['reports', neighborhoodId, months, day],
    queryFn: ({ signal }) => mobileApi.getReport(neighborhoodId, months, day, signal),
    retry: false,
  });
  const trends = [...(report.data?.daily_trends ?? [])]
    .sort((left, right) => (left.day_of_week + 6) % 7 - (right.day_of_week + 6) % 7);

  return (
    <ScrollView contentContainerStyle={ui.screen}>
      <Text style={ui.title}>Doluluk raporu</Text>
      {previewMode && <Text>Örnek veri · Beşyol / İAÜ T Blok</Text>}
      <View style={{ flexDirection: 'row', gap: 8 }}>
        {periods.map((period) => (
          <Choice key={period} title={`${period} Ay`} color={months === period ? '#15803D' : '#475569'}
            onPress={() => setMonths(period)} />
        ))}
      </View>
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 6 }}>
        <Choice title="Tüm Günler" color={day === undefined ? '#15803D' : '#475569'} onPress={() => setDay(undefined)} />
        {days.map((option) => (
          <Choice key={option} title={['Paz', 'Pzt', 'Sal', 'Çar', 'Per', 'Cum', 'Cmt'][option]} accessibilityLabel={weekdays[option]}
            color={day === option ? '#15803D' : '#475569'} onPress={() => setDay(option)} />
        ))}
      </View>
      {report.isFetching && <Text>Rapor yükleniyor…</Text>}
      {report.isError && <View style={[ui.card, { alignItems: 'center', paddingVertical: 28 }]}>
        <Icon name="reports" color={palette.green} size={40} />
        <Text style={{ textAlign: 'center', color: palette.ink }}>{report.error.message}</Text>
        <Choice title="Tekrar dene" onPress={() => void report.refetch()} />
      </View>}
      {report.isSuccess && (
        <View style={ui.card}>
          <Text style={ui.subtitle}>Günlere göre ortalama doluluk</Text>
          {trends.length ? (
            <BarChart maxValue={5} noOfSections={5} height={150} barWidth={23} spacing={12} frontColor="#15803D"
              data={trends.map((item) => ({ label: item.day_name.slice(0, 3), value: item.avg_fill_level }))} />
          ) : <Text>Bu dönem için ölçüm yok.</Text>}
          <Text style={ui.subtitle}>En kritik konteynerler</Text>
          {!report.data.top_critical_containers.length && <Text>Riskli veya kritik kayıt yok.</Text>}
          {report.data.top_critical_containers.map((item) => (
            <Text key={item.container_id}>{item.code} · {item.avg_fill_level.toFixed(1)}/5 · {item.risky_critical_count} riskli veya kritik kayıt</Text>
          ))}
        </View>
      )}
    </ScrollView>
  );
}
