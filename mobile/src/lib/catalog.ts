import type { ModelFile } from './types.ts';

function hf(name: string, repo: string, sha: string, file: string, bytes: number, license: string, note: string): ModelFile {
  return {
    id: `${repo}/${file}`,
    name, repo, file, bytes, license, note,
    // Pinned to one commit, so the file can't change under us.
    url: `https://huggingface.co/${repo}/resolve/${sha}/${file}`,
  };
}

/** Starter models. All are under licences that allow commercial use (Apache 2.0 or MIT). */
export const CATALOG: ModelFile[] = [
  hf('Qwen 3.5 0.8B', 'unsloth/Qwen3.5-0.8B-GGUF', '6ab461498e2023f6e3c1baea90a8f0fe38ab64d0', 'Qwen3.5-0.8B-Q4_K_M.gguf', 532517120, 'Apache 2.0', 'Quick and light. Best for short questions.'),
  hf('Qwen 3.5 2B', 'unsloth/Qwen3.5-2B-GGUF', 'f6d5376be1edb4d416d56da11e5397a961aca8ae', 'Qwen3.5-2B-Q4_K_M.gguf', 1280835840, 'Apache 2.0', 'A good balance for most phones.'),
  hf('Phi-4 Mini', 'unsloth/Phi-4-mini-instruct-GGUF', '78eb92a46fc37e6b524df991ed9aca9bc6aa7b80', 'Phi-4-mini-instruct-Q4_K_M.gguf', 2491874272, 'MIT', 'Strong at maths and step-by-step problems.'),
  hf('Qwen 3.5 4B', 'unsloth/Qwen3.5-4B-GGUF', 'e87f176479d0855a907a41277aca2f8ee7a09523', 'Qwen3.5-4B-Q4_K_M.gguf', 2740937888, 'Apache 2.0', 'Better answers, for phones with more memory.'),
  hf('Gemma 4 E2B', 'unsloth/gemma-4-E2B-it-GGUF', '0314792d7f1f7e229411f620751375812bb9faf2', 'gemma-4-E2B-it-Q4_K_M.gguf', 3106738272, 'Apache 2.0', 'Google’s phone model. Good at writing.'),
];

/** The first-run suggestion comes from these: one general model per phone size. */
export const STARTERS = CATALOG.filter((m) => m.name.startsWith('Qwen'));
