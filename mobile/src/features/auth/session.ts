import type { Session } from '@supabase/supabase-js';
import { QueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';
import { AppState } from 'react-native';
import { supabase } from '../../shared/supabase';
import { useAppStore } from '../../store/useAppStore';

export const queryClient = new QueryClient();

export function useSession() {
  const [session, setSession] = useState<Session | null | undefined>(supabase ? undefined : null);

  useEffect(() => {
    const client = supabase;
    if (!client) return;

    let userId: string | undefined;
    const { data: { subscription } } = client.auth.onAuthStateChange((_event, nextSession) => {
      if (userId !== nextSession?.user.id) {
        queryClient.clear();
        useAppStore.getState().setNeighborhoodId('');
        userId = nextSession?.user.id;
      }
      setSession(nextSession);
    });

    const appState = AppState.addEventListener('change', (state) => {
      if (state === 'active') void client.auth.startAutoRefresh();
      else void client.auth.stopAutoRefresh();
    });

    return () => {
      subscription.unsubscribe();
      appState.remove();
      void client.auth.stopAutoRefresh();
    };
  }, []);

  return session;
}
