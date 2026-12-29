import type { ModelFile } from './types.ts';

const API = 'https://huggingface.co/api/models';

export type HubModel = { repo: string; name: string; author: string; downloads: number };

export function prettyName(repo: string): string {
  return (repo.split('/')[1] ?? repo).replace(/[-_.]?gguf$/i, '').replace(/[-_]+/g, ' ').trim();
}

async function getJson(url: string, signal?: AbortSignal): Promise<unknown> {
  let res: Response;
  try {
    res = await fetch(url, { signal });
  } catch (e) {
    if (signal?.aborted) throw e;
    throw new Error('Can’t reach Hugging Face. Check your internet connection.');
  }
  if (res.status === 401 || res.status === 403) throw new Error('The owner of this model requires a sign-in, so it can’t be downloaded here.');
  if (res.status === 429) throw new Error('Too many searches in a row. Wait a minute and try again.');
  if (!res.ok) throw new Error(`Hugging Face returned an error (${res.status}). Try again later.`);
  return res.json();
}

/** Searches public models in the format the engine reads (GGUF), most downloaded first. */
export async function searchModels(query: string, signal?: AbortSignal): Promise<HubModel[]> {
  const q = new URLSearchParams({ search: query, filter: 'gguf', pipeline_tag: 'text-generation', sort: 'downloads', direction: '-1', limit: '25' });
  // Newer chat models that also see pictures are filed under a second tag.
  const q2 = new URLSearchParams(q);
  q2.set('pipeline_tag', 'image-text-to-text');
  const pages = (await Promise.all([getJson(`${API}?${q}`, signal), getJson(`${API}?${q2}`, signal)])) as
    { id: string; downloads?: number; gated?: unknown }[][];
  return pages
    .flat()
    .filter((m) => typeof m.id === 'string' && !m.gated)
    .map((m) => ({ repo: m.id, name: prettyName(m.id), author: m.id.split('/')[0]!, downloads: m.downloads ?? 0 }))
    .sort((a, b) => b.downloads - a.downloads)
    .slice(0, 30);
}

const QUANT = /(?:^|[-_.])((?:UD-)?(?:IQ|Q)\d(?:_[A-Z0-9]+)*|BF16|F16|F32)(?=\.gguf$)/i;

export function quantOf(file: string): string {
  return QUANT.exec(file)?.[1]?.toUpperCase() ?? '';
}

type Sibling = { rfilename: string; size?: number };

/** Picks the files a person can use from a repo: whole chat models, smallest first. */
export function usableFiles(repo: string, sha: string, siblings: Sibling[], license?: string): ModelFile[] {
  return siblings
    .filter(({ rfilename: f, size }) =>
      /\.gguf$/i.test(f) && !!size &&
      !/mmproj|imatrix|(^|[-_/])(mtp|draft)[-_]/i.test(f) && // add-ons, not chat models
      !/-\d{5}-of-\d{5}\.gguf$/i.test(f)) // split into parts: always far too big for a phone
    .map(({ rfilename: file, size }) => ({
      id: `${repo}/${file}`,
      name: [prettyName(repo), quantOf(file)].filter(Boolean).join(' '),
      repo, file, license,
      bytes: size!,
      url: `https://huggingface.co/${repo}/resolve/${sha}/${file.split('/').map(encodeURIComponent).join('/')}`,
    }))
    .sort((a, b) => a.bytes - b.bytes);
}

/** Q4_K_M is the usual sweet spot between size and quality. */
export function bestFile(files: ModelFile[]): ModelFile | undefined {
  return files.find((f) => quantOf(f.file) === 'Q4_K_M') ?? files.find((f) => /^(UD-)?Q4/.test(quantOf(f.file))) ?? files[0];
}

export async function listFiles(repo: string, signal?: AbortSignal): Promise<ModelFile[]> {
  const d = (await getJson(`${API}/${repo}?blobs=true`, signal)) as {
    sha: string; siblings?: Sibling[]; tags?: string[]; gated?: unknown;
  };
  if (d.gated) throw new Error('The owner of this model requires a sign-in, so it can’t be downloaded here.');
  const license = d.tags?.find((t) => t.startsWith('license:'))?.slice(8);
  return usableFiles(repo, d.sha, d.siblings ?? [], license);
}
