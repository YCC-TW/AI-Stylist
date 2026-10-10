import { ApiError, request } from './client';
import type { UserProfileRead, UserProfileWrite } from '../types/profile';

const path = '/api/v1/profile';

export const profileApi = {
  get: async (): Promise<UserProfileRead | null> => {
    try { return await request<UserProfileRead>(path); }
    catch (error) {
      if (error instanceof ApiError && error.status === 404) return null;
      throw error;
    }
  },
  save: (values: UserProfileWrite) => request<UserProfileRead>(path, {
    method: 'PUT', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(values),
  }),
};
