import { SITE_CONFIG } from '../constants/siteConfig';

interface VerifiedVideo {
  youtubeId: string;
  name: string;
  description: string;
  uploadDate: string;
  thumbnailUrl: string;
  duration: string;
}

// Public, embeddable KESHER videos with exact article backlinks, verified
// through YouTube Data API on 2027-01-01. Fail closed for new/replaced videos.
export function getVerifiedArticleVideoSchema(slug: string, youtubeId: string | undefined, records: Record<string, VerifiedVideo>) {
  const video = records[slug];
  if (!video || !youtubeId || video.youtubeId !== youtubeId || !/^[A-Za-z0-9_-]{11}$/.test(youtubeId)) return null;
  return {
    '@type': 'VideoObject',
    '@id': `${SITE_CONFIG.url}/blog/${slug}#video`,
    name: video.name,
    description: video.description,
    thumbnailUrl: video.thumbnailUrl,
    uploadDate: video.uploadDate,
    duration: video.duration,
    embedUrl: `https://www.youtube-nocookie.com/embed/${youtubeId}`,
    url: `https://www.youtube.com/watch?v=${youtubeId}`,
    inLanguage: 'he',
    publisher: { '@id': `${SITE_CONFIG.url}/#business` },
  };
}
