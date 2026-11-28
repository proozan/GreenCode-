import { create } from 'zustand';

type AppState = {
  neighborhoodId: string;
  setNeighborhoodId: (id: string) => void;
};

export const useAppStore = create<AppState>((set) => ({
  neighborhoodId: '',
  setNeighborhoodId: (neighborhoodId) => set({ neighborhoodId }),
}));
