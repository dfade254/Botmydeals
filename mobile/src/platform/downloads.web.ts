/** Browser stand-in: pretends to download, so the progress screens can be checked. */
import type { ModelFile } from '../lib/types';
import type { DownloadEvents } from './downloads';

type Job = { model: ModelFile; got: number; on: DownloadEvents; timer?: ReturnType<typeof setInterval> };
const jobs = new Map<string, Job>();
function run(job: Job) {
  job.timer = setInterval(() => {
    job.got = Math.min(job.model.bytes, job.got + job.model.bytes / 12);
    if (job.got < job.model.bytes) return job.on.progress(job.model, job.got);
    clearInterval(job.timer);
    jobs.delete(job.model.id);
    job.on.done(job.model);
  }, 150);
}
export function startDownload(model: ModelFile, on: DownloadEvents) {
  const job = { model, got: 0, on };
  jobs.set(model.id, job);
  run(job);
}
export async function restoreDownloads(_on: DownloadEvents) {}
export const pauseDownload = async (id: string) => clearInterval(jobs.get(id)?.timer);
export async function resumeDownload(id: string) {
  const job = jobs.get(id);
  if (job) run(job);
  return !!job;
}
export async function cancelDownload(id: string) {
  clearInterval(jobs.get(id)?.timer);
  jobs.delete(id);
}
