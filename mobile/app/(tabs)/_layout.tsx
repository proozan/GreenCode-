import { Tabs } from 'expo-router';

export default function TabLayout() {
  return (
    <Tabs screenOptions={{ tabBarActiveTintColor: '#15803D' }}>
      <Tabs.Screen name="report-status" options={{ title: 'Durum bildir' }} />
    </Tabs>
  );
}
