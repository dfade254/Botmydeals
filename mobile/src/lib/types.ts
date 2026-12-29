export type ModelFile = {
  /** `<repo>/<file>`: unique, and stable across app updates. */
  id: string;
  name: string;
  repo: string;
  file: string;
  url: string;
  bytes: number;
  license?: string;
  note?: string;
};

export type InstalledModel = ModelFile & { path: string; addedAt: number };

export type DownloadState = {
  model: ModelFile;
  received: number;
  status: 'active' | 'paused' | 'failed';
  error?: string;
};

export type Message = {
  id: string;
  role: 'user' | 'assistant';
  text: string;
  thinking?: string;
  /** Part of a picture request, so the chat model never sees it. */
  picture?: boolean;
  /** File name of a picture made on the phone. */
  image?: string;
  error?: string;
  stopped?: boolean;
  /** e.g. "Qwen 3.5 2B · 18 words/s": what made this answer and how fast. */
  meta?: string;
};

export type Chat = {
  id: string;
  title: string;
  updatedAt: number;
  messages: Message[];
};

export type Settings = {
  onboarded: boolean;
  activeModelId: string | null;
  instructions: string;
  temperature: number;
  thinking: boolean;
  useGpu: boolean;
};

export type DeviceInfo = {
  name: string;
  totalMemory: number;
  freeStorage: number;
  /** False on 32-bit phones, which the AI engine doesn't support. */
  supported: boolean;
};
