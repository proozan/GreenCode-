import { Tabs } from 'expo-router';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import { Icon } from '../../src/shared/controls';
import { palette } from '../../src/shared/styles';

const tabs = [
  { name: 'report-status', title: 'Durum bildir', icon: 'status' },
  { name: 'map', title: 'Harita', icon: 'map' },
  { name: 'reports', title: 'Raporlar', icon: 'reports' },
  { name: 'routes', title: 'Rotalar', icon: 'routes' },
] as const;

export default function TabLayout() {
  const { bottom } = useSafeAreaInsets();
  return (
    <Tabs screenOptions={{
      headerStyle: { backgroundColor: palette.paper },
      headerTintColor: palette.ink,
      headerTitleStyle: { fontSize: 25, fontWeight: '800' },
      headerShadowVisible: false,
      tabBarActiveTintColor: palette.ink,
      tabBarInactiveTintColor: '#FFF',
      tabBarActiveBackgroundColor: palette.paper,
      tabBarLabelStyle: { fontSize: 11, fontWeight: '700' },
      tabBarItemStyle: { borderRadius: 15, marginHorizontal: 2, paddingVertical: 4 },
      tabBarStyle: {
        position: 'absolute', bottom: Math.max(10, bottom), left: 9, right: 9, height: 67,
        padding: 6, paddingBottom: 6, backgroundColor: '#222321', borderTopWidth: 0, borderRadius: 22,
      },
    }}>
      {tabs.map(({ name, title, icon }) => (
        <Tabs.Screen key={name} name={name} options={{
          title, tabBarIcon: ({ focused }) => <Icon name={icon} color={focused ? palette.ink : '#FFF'} />,
        }} />
      ))}
    </Tabs>
  );
}
