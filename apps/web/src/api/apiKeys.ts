import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';

import { apiRequest } from './client';

export type KeyExpiry = 30 | 90 | 365 | null;
export type ApiKey = {
  id: string;
  name: string;
  hint: string;
  can_write: boolean;
  created_at: string;
  last_used_at: string | null;
  expires_at: string | null;
};
/** A key just made: `token` comes in this answer only. */
export type NewApiKey = ApiKey & { token: string };
export type NewKeyBody = { name: string; can_write: boolean; expires_in_days: KeyExpiry };

export const apiKeysKey = ['me', 'api-keys'] as const;

export function useApiKeys() {
  return useQuery({
    queryKey: apiKeysKey,
    queryFn: ({ signal }) => apiRequest<ApiKey[]>('/me/api-keys', { signal }),
  });
}

export function useCreateApiKey() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: NewKeyBody) =>
      apiRequest<NewApiKey>('/me/api-keys', { method: 'POST', body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: apiKeysKey }),
  });
}

export function useRevokeApiKey() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => apiRequest<null>(`/me/api-keys/${id}`, { method: 'DELETE' }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: apiKeysKey }),
  });
}
