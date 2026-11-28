import { create } from 'zustand';
import type { RoutePlan } from '../shared/types';

type AppState = {
  activeRoute: RoutePlan | null;
  setActiveRoute: (route: RoutePlan | null) => void;
};

export const useAppStore = create<AppState>((set) => ({
  activeRoute: null,
  setActiveRoute: (activeRoute) => set({ activeRoute }),
}));
