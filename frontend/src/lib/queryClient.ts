import { QueryClient } from '@tanstack/react-query'
import { ApiError } from '../api/client'

export function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: 60_000,
        refetchOnWindowFocus: false,
        // 4xx/5xx from the API are answers, not glitches: only retry when it was unreachable.
        retry: (count, err) => count < 2 && err instanceof ApiError && err.code === 'unreachable',
      },
    },
  })
}
