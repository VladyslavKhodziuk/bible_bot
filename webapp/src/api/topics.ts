import { useQuery } from '@tanstack/react-query'
import { apiFetch } from './client'
import type { components } from './schema'

export type TopicOut = components['schemas']['TopicOut']
export type TopicDetailOut = components['schemas']['TopicDetailOut']

export function useTopics() {
  return useQuery({
    queryKey: ['topics'],
    queryFn: () => apiFetch<TopicOut[]>('/api/topics'),
    staleTime: Infinity,
  })
}

export function useTopic(id: string) {
  return useQuery({
    queryKey: ['topic', id],
    queryFn: () => apiFetch<TopicDetailOut>(`/api/topics/${id}`),
    staleTime: Infinity,
  })
}
