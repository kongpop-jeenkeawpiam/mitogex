import { apiRequest } from './client';
import type { PubMedArticle } from '../types/api';

const articleCache = new Map<string, PubMedArticle>();

export async function fetchPubMedArticle(pmid: string): Promise<PubMedArticle> {
  const clean = pmid.trim();
  const cached = articleCache.get(clean);
  if (cached) return cached;

  const article = await apiRequest<PubMedArticle>(`/api/pubmed/${encodeURIComponent(clean)}`, {
    skipAuthRefresh: true,
  });
  articleCache.set(clean, article);
  return article;
}
