import React, { useMemo } from 'react';
import { useParams, Link } from 'react-router-dom';
import { FaWhatsapp } from 'react-icons/fa';
import { FiCalendar } from 'react-icons/fi';
import DOMPurify from 'dompurify';
import posts from '../../data/publishedPosts';
import articleVideos from '../../data/articleVideos.json';
import verifiedArticleVideoMetadata from '../../data/verifiedArticleVideoMetadata.json';
import { getVerifiedArticleVideoSchema } from '../../lib/verifiedArticleVideoSchema';
import articleSearchPresentation from '../../data/articleSearchPresentation.json';
import ArticleVideoCard from '../../components/ArticleVideoCard/ArticleVideoCard';
import MetaTags from '../../components/SEO/MetaTags';
import SchemaOrg from '../../components/SEO/SchemaOrg';
import LeadMagnet from '../../components/LeadMagnet/LeadMagnet';
import ShareButtons from '../../components/ShareButtons/ShareButtons';
import GooglePreferredSource from '../../components/GooglePreferredSource/GooglePreferredSource';
import SignatureMark from '../../components/Signature/SignatureMark';
import LandingCalloutBanner from '../../components/LandingCalloutBanner/LandingCalloutBanner';
import { getLandingTargetForPost } from '../../utils/landingCalloutHelper';
import { getArticleNextStep } from '../../lib/articleNextStep';
import { printablesForArticle, printablePath } from '../../features/printables/registry';
import { SITE_CONFIG } from '../../constants/siteConfig';
import { PARENTING_COORDINATION_CONTACT_URL, PARENTING_COORDINATION_WHATSAPP_MESSAGE } from '../../lib/parentingCoordination';
import { getImageDimensions } from '../../data/imageDimensions';
import NotFound from '../NotFound/NotFound';
import styles from './BlogPost.module.css';

const financialLegacyIds = new Set(['money-fights-communication','marriage-preparation-money-fights','marriage-prep-financial-expectations-2026-08-24']);
const articleCtaCopy = (post: (typeof posts)[number]) => {
  const subcategory = 'subcategory' in post && typeof post.subcategory === 'string' ? post.subcategory : '';
  const context = `${post.category} ${subcategory} ${post.title}`;

  if (financialLegacyIds.has(post.id) || post.category === 'כלכלת המשפחה') {
    return 'גם כשהנושא נראה כמו מספרים, ההרגלים וההסכמות בבית חשובים. אפשר לברר עם שירה האם ליווי כלכלי־משפחתי מתאים לכם, בלי למסור פרטים כלכליים רגישים בפנייה הראשונה.';
  }

  if (post.category === 'תיאום הורי') {
    return 'כשמחלוקות בין הורים נמשכות, אפשר לברר מהו סוג הליווי המתאים, ומהם גבולות התהליך. חשוב לבדוק התאמה ובטיחות לפני התחלה.';
  }

  if (/רילוקיישן|עלייה|הגירה/.test(context)) {
    return 'אם המעבר, החזרה לארץ או השינוי הגדול משפיעים גם על הקשר או על האווירה בבית, אפשר לפנות לשירה לייעוץ פרטני. יחד אפשר לעשות סדר במה שקורה ולבחון צעדים שמתאימים לכם.';
  }

  if (/הור|ילד|כיתה|קשב|מחונ/.test(context)) {
    return 'אם הנושא במאמר דומה למה שקורה אצלכם בבית, אפשר לפנות לשירה לייעוץ פרטני. יחד אפשר להבין מה עומד מאחורי הקושי ולבחור צעדים שמתאימים לילד ולמשפחה.';
  }

  if (/רווק|דייט|היכרות|מציאת זוגיות/.test(context)) {
    return 'אם השאלות במאמר פוגשות את מה שקורה אצלך עכשיו, אפשר לפנות לשירה לייעוץ פרטני וממוקד. יחד אפשר לברר את הדפוסים, הצרכים והצעדים הבאים שמתאימים לך.';
  }

  return 'אם מה שקראתם כאן דומה למה שקורה אצלכם בזוגיות, אפשר לפנות לשירה לייעוץ פרטני וממוקד. יחד אפשר לעשות סדר בקושי, בתקשורת ובצעדים הבאים שמתאימים לכם.';
};

const BlogPost: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const post = posts.find((candidate) => candidate.id === id);
  const canonicalRouteKey = post?.id || '';
  const articleVideo = post
    ? (articleVideos as Record<string, { youtubeId?: string; youtubeShortId?: string; shortYoutubeId?: string; title?: string }>)[post.id]
    : undefined;

  const videoSchema = useMemo(() => getVerifiedArticleVideoSchema(canonicalRouteKey, articleVideo?.youtubeId, verifiedArticleVideoMetadata), [canonicalRouteKey, articleVideo?.youtubeId]);

  const schemaData = useMemo(() => ({
    "@context": "https://schema.org",
    "@graph": [
      {
        "@type": "Article",
        "@id": `${SITE_CONFIG.url}/blog/${canonicalRouteKey}#article`,
        "headline": post?.title || "",
        ...(post?.image ? { "image": `${SITE_CONFIG.url}${post.image}` } : {}),
        "url": `${SITE_CONFIG.url}/blog/${canonicalRouteKey}`,
        "datePublished": post?.date || "",
        "dateModified": (post && 'updatedAt' in post && typeof post.updatedAt === 'string' && post.updatedAt.trim())
          ? post.updatedAt.trim()
          : (post?.date || ""),
        "author": post?.category === 'כלכלת המשפחה' && post.author === 'מערכת אתר קשר'
          ? { "@type": "Organization", "@id": `${SITE_CONFIG.url}/#editorial-team`, "name": "מערכת אתר קשר", "url": SITE_CONFIG.url, "parentOrganization": { "@id": `${SITE_CONFIG.url}/#business` } }
          : { "@type": "Person", "@id": `${SITE_CONFIG.url}/#shira`, "name": SITE_CONFIG.author, "url": `${SITE_CONFIG.url}/about` },
        "publisher": {
          "@type": "LocalBusiness",
          "@id": `${SITE_CONFIG.url}/#business`
        },
        "mainEntityOfPage": {
          "@type": "WebPage",
          "@id": `${SITE_CONFIG.url}/blog/${canonicalRouteKey}`
        },
        ...(post?.category === 'כלכלת המשפחה' ? { "isPartOf": { "@id": `${SITE_CONFIG.url}/blog/category/family-finances#webpage` }, "about": { "@type": "Thing", "name": "כלכלת המשפחה" } } : {}),
        ...(post?.category === 'תיאום הורי' ? {
          "isPartOf": { "@id": `${SITE_CONFIG.url}/blog/category/parenting-coordination#webpage` },
          "about": { "@type": "Thing", "name": "תיאום הורי" }
        } : {}),
        "inLanguage": "he",
        "description": post?.excerpt || "",
        "articleBody": post?.content?.replace(/<[^>]+>/g, ' ') || "",
        ...(videoSchema ? { "video": { "@id": videoSchema['@id'] } } : {})
      },
      ...(videoSchema ? [videoSchema] : []),
      {
        "@type": "BreadcrumbList",
      "@id": `${SITE_CONFIG.url}/blog/${canonicalRouteKey}#breadcrumb`,
        "itemListElement": [
          {
            "@type": "ListItem",
            "position": 1,
            "name": "עמוד הבית",
            "item": SITE_CONFIG.url
          },
          {
            "@type": "ListItem",
            "position": 2,
            "name": "בלוג",
            "item": `${SITE_CONFIG.url}/blog`
          },
          ...(post?.category === 'כלכלת המשפחה' ? [{ "@type": "ListItem", "position": 3, "name": "כלכלת המשפחה", "item": `${SITE_CONFIG.url}/blog/category/family-finances` }] : []),
          ...(post?.category === 'תיאום הורי' ? [{
            "@type": "ListItem",
            "position": 3,
            "name": "תיאום הורי",
            "item": `${SITE_CONFIG.url}/blog/category/parenting-coordination`
          }] : []),
          {
            "@type": "ListItem",
            "position": post?.category === 'תיאום הורי' || post?.category === 'כלכלת המשפחה' ? 4 : 3,
            "name": post?.title || "",
            "item": `${SITE_CONFIG.url}/blog/${canonicalRouteKey}`
          }
        ]
      }
    ]
  }), [post, canonicalRouteKey, videoSchema]);

  if (!post) {
    return <NotFound />;
  }

  // Preserve the exact published article source for signed article verification.
  // Related finance links for legacy articles are rendered in the separate CTA block.
  const safeContent = DOMPurify.sanitize(post.content);
  const shareUrl = `${SITE_CONFIG.url}/blog/${canonicalRouteKey}`;
  const directAnswer = 'directAnswer' in post && typeof post.directAnswer === 'string'
    ? post.directAnswer.trim()
    : '';
  const articleSummary = directAnswer || post.excerpt.trim();
  const relatedService = financialLegacyIds.has(post.id)
    ? { url: '/services/family-financial-guidance', label: 'ליווי כלכלי לזוגות ומשפחות' }
    : 'serviceUrl' in post
    && 'serviceLabel' in post
    && typeof post.serviceUrl === 'string'
    && typeof post.serviceLabel === 'string'
    ? { url: post.serviceUrl, label: post.serviceLabel }
    : null;
  const ctaCopy = articleCtaCopy(post);
  const isCoordinationArticle = post.category === 'תיאום הורי';
  const isFinancialArticle = post.category === 'כלכלת המשפחה';
  const isEditorialTeamPost = post.author === 'מערכת אתר קשר';
  const landingTarget = getLandingTargetForPost(post);
  const nextStep = getArticleNextStep(post);
  const displayCategory = post.category === 'הנחיית הורים' ? 'הדרכת הורים' : post.category;
  const postSubcategory = 'subcategory' in post && typeof post.subcategory === 'string' ? post.subcategory : '';
  const giftedPillarId = 'how-to-identify-a-gifted-child-parents-guide';
  const isGiftedArticle = /מחונ/.test(`${post.title} ${postSubcategory}`);
  const configuredRelatedPostIds = 'relatedPostIds' in post && Array.isArray(post.relatedPostIds)
    ? post.relatedPostIds.filter((relatedId): relatedId is string => typeof relatedId === 'string')
    : [];
  // Related navigation is presentation-only. Metadata must match the verified article source.
  const searchPresentation = (articleSearchPresentation as Record<string, { related?: string[] }>)[post.id];
  const relatedPostIds = Array.from(new Set([
    ...(searchPresentation?.related ?? []),
    ...configuredRelatedPostIds,
    ...(isGiftedArticle && post.id !== giftedPillarId ? [giftedPillarId] : []),
  ])).filter((relatedId) => relatedId !== post.id);
  const relatedPrintables = printablesForArticle(post.id);
  const relatedPosts = relatedPostIds.flatMap((relatedId) => {
    const relatedPost = posts.find((candidate) => candidate.id === relatedId);
    return relatedPost ? [relatedPost] : [];
  });
  const imageMeta = post as typeof post & {
    imageProvider?: string;
    imageSourceUrl?: string;
    imageCredit?: string;
    imageCreditUrl?: string;
    imageIsFallback?: boolean;
  };

  return (
    <article className={styles.post}>
      <MetaTags
        title={post.title}
        description={post.excerpt}
        ogType="article"
        image={post.category === 'תיאום הורי'
          ? '/images/generated/services/parenting-room.jpg'
          : post.category === 'כלכלת המשפחה' && post.image?.toLowerCase().endsWith('.svg')
            ? '/images/generated/site/home-hero.jpg'
            : post.image}
        canonical={`${SITE_CONFIG.url}/blog/${canonicalRouteKey}`}
      />
      <SchemaOrg data={schemaData} />
      <header className={styles.header}>
        <div className="container">
          <Link to="/blog" className={styles.backLink}>← חזרה לבלוג</Link>
          {isCoordinationArticle ? <Link to="/blog/category/parenting-coordination" className={styles.category}>{displayCategory}</Link> : isFinancialArticle ? <Link to="/blog/category/family-finances" className={styles.category}>{displayCategory}</Link> : <span className={styles.category}>{displayCategory}</span>}
          <h1 className={styles.title}>{post.title}</h1>
          {articleSummary && (
            <div className={styles.directAnswer} role="region" aria-label="תשובה תמציתית">
              <h2 className={styles.directAnswerBadge}>תקציר מעשי</h2>
              <p className={styles.directAnswerText}>{articleSummary}</p>
            </div>
          )}
          <div className={styles.authorByline}>
            <span>מאת: </span>
            {post.author === 'מערכת אתר קשר' ? <span className={styles.authorLink}>מערכת אתר קשר</span> : <Link to="/about" className={styles.authorLink}>{post.author || SITE_CONFIG.author}</Link>}
            <span className={styles.metaDivider}>•</span>
            <span className={styles.date} data-kesher-article-date={post.date}>{new Date(post.date).toLocaleDateString('he-IL', { timeZone: 'UTC' })}</span>
            {'updatedAt' in post && typeof post.updatedAt === 'string' && post.updatedAt && post.updatedAt !== post.date && (
              <>
                <span className={styles.metaDivider}>•</span>
                <span className={styles.updatedDate}>עודכן: {new Date(post.updatedAt).toLocaleDateString('he-IL', { timeZone: 'UTC' })}</span>
              </>
            )}
          </div>
          <ShareButtons
            title={post.title}
            url={shareUrl}
            itemId={post.id}
            placement="article_top"
          />
        </div>
      </header>
      <div className={`container ${styles.container}`}>
        <div className={styles.mainContent}>
          {post.image && (
            <>
              <div className={styles.imageWrapper}>
                <img
                  data-kesher-article-hero
                  src={post.image}
                  alt={post.imageAlt || post.title}
                  className={styles.image}
                  fetchPriority="high"
                  {...getImageDimensions(post.image)}
                />
              </div>
              {imageMeta.imageCredit && imageMeta.imageCreditUrl && (
                <p className={styles.imageCredit}>
                  <a href={imageMeta.imageCreditUrl} target="_blank" rel="noopener noreferrer">
                    {imageMeta.imageCredit}
                  </a>
                </p>
              )}
            </>
          )}
          <div className={styles.content} data-kesher-article-body dangerouslySetInnerHTML={{ __html: safeContent }} />
          {relatedPrintables.length > 0 && (
            <section className={styles.evidenceSection} aria-label="כלים מעשיים להורדה">
              <h3 className={styles.evidenceHeading}>מקריאה לתרגול: דפי עבודה בחינם</h3>
              <ul className={styles.evidenceList}>{relatedPrintables.map(p => <li key={p.slug} className={styles.evidenceItem}><Link to={printablePath(p.slug)} className={styles.evidenceLink}>{p.title}</Link></li>)}</ul>
              <p>כלים להדפסה, ללא הרשמה וללא מסירת מידע אישי.</p>
            </section>
          )}
          {relatedPosts.length > 0 && (
            <section className={styles.evidenceSection} aria-label="מאמרים נוספים בנושא">
              <h3 className={styles.evidenceHeading}>להעמקה בנושא</h3>
              <ul className={styles.evidenceList}>
                {relatedPosts.map((relatedPost) => (
                  <li key={relatedPost.id} className={styles.evidenceItem}>
                    <Link to={`/blog/${relatedPost.id}`} className={styles.evidenceLink}>
                      {relatedPost.title}
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          )}
          {'expertInsight' in post && typeof post.expertInsight === 'string' && post.expertInsight.trim() && (
            <aside className={styles.expertInsight} aria-label="תובנת מומחה מאת שירה סהרוני">
              <div className={styles.expertInsightHeader}>תובנת מומחה — שירה סהרוני</div>
              <p className={styles.expertInsightText}>{post.expertInsight.trim()}</p>
            </aside>
          )}
          {'evidence' in post && Array.isArray(post.evidence) && post.evidence.length > 0 && (
            <section className={styles.evidenceSection} aria-label="מקורות ואסמכתאות מקצועיות">
              <h3 className={styles.evidenceHeading}>מקורות ואסמכתאות מקצועיות</h3>
              <ul className={styles.evidenceList}>
                {(post.evidence as Array<{ title: string; url?: string; source?: string; note?: string }>).map((item, idx) => (
                  <li key={idx} className={styles.evidenceItem}>
                    {item.url ? (
                      <a href={item.url} target="_blank" rel="noopener noreferrer" className={styles.evidenceLink}>
                        {item.title}
                      </a>
                    ) : (
                      <span className={styles.evidenceTitle}>{item.title}</span>
                    )}
                    {item.source && <span className={styles.evidenceSource}> — {item.source}</span>}
                    {item.note && <p className={styles.evidenceNote}>{item.note}</p>}
                  </li>
                ))}
              </ul>
            </section>
          )}
          {articleVideo?.youtubeId && (
            <ArticleVideoCard
              youtubeId={articleVideo.youtubeId}
              title={articleVideo.title || post.title}
              poster={post.image || undefined}
            />
          )}
          {landingTarget && <LandingCalloutBanner target={landingTarget} />}
          {!isEditorialTeamPost && (
            <SignatureMark tone="article" label="שלכם," className={styles.articleSignature} />
          )}
          <ShareButtons
            title={post.title}
            url={shareUrl}
            itemId={post.id}
            placement="article_bottom"
          />
          <aside className={styles.nextStepCard} aria-label="המשך מותאם לנושא המאמר">
            <span className={styles.nextStepEyebrow}>{nextStep.eyebrow}</span>
            <h3 className={styles.nextStepTitle}>{nextStep.title}</h3>
            <p className={styles.nextStepDescription}>{nextStep.description}</p>
            <div className={styles.nextStepActions}>
              {nextStep.primaryLink.isExternalOrStatic ? (
                <a href={nextStep.primaryLink.to} className={styles.nextStepPrimary}>
                  {nextStep.primaryLink.label}
                </a>
              ) : (
                <Link to={nextStep.primaryLink.to} className={styles.nextStepPrimary}>
                  {nextStep.primaryLink.label}
                </Link>
              )}
              {nextStep.secondaryLink && (
                <Link to={nextStep.secondaryLink.to} className={styles.nextStepSecondary}>
                  {nextStep.secondaryLink.label}
                </Link>
              )}
            </div>
          </aside>
          {nextStep.showConflictLeadMagnet && <LeadMagnet />}
          <GooglePreferredSource />
          <p className={styles.disclaimer}>המאמר מספק מידע כללי ואינו מחליף ייעוץ מקצועי המותאם למצב האישי או המשפחתי.</p>
        </div>
        <aside className={styles.sidebar}>
          {'video' in post && post.video && (
            <div className={styles.videoCard}>
              <h3>🎬 הסבר קצר בנושא</h3>
              <div className={styles.videoWrapper}>
                <video
                  src={post.video as string}
                  controls
                  playsInline
                  preload="metadata"
                  className={styles.video}
                  poster={post.image || undefined}
                />
              </div>
            </div>
          )}
          <div className={styles.ctaCard} data-analytics-location="article_sidebar">
            <h3>צריכים עזרה עם הנושא הזה?</h3>
            <p>{isCoordinationArticle ? 'לפני תחילת תיאום הורי נבדוק התאמה, בטיחות ומסגרת מתאימה.' : 'אני כאן כדי ללוות אתכם בתהליך אישי ומותאם לכם.'}</p>
            {relatedService && (
              <Link to={relatedService.url} className={styles.ctaButton}>{relatedService.label}</Link>
            )}
            <Link to={isCoordinationArticle ? PARENTING_COORDINATION_CONTACT_URL : SITE_CONFIG.links.appointment} className={styles.ctaButton}>{isCoordinationArticle ? 'בירור התאמה לתיאום הורי' : 'קביעת פגישת ייעוץ'}</Link>
          </div>
        </aside>
      </div>
      <div className={`container ${styles.finalCtaContainer}`}>
        <section className={styles.articleContactCta} aria-label="פנייה לשירה סהרוני" data-analytics-location="article_bottom">
          <h3>זה פוגש משהו שקורה אצלכם?</h3>
          <p>{ctaCopy}</p>
          <div className={styles.contactActions}>
            <Link to={isCoordinationArticle ? PARENTING_COORDINATION_CONTACT_URL : SITE_CONFIG.links.appointment} className={styles.appointmentBtn}>
              <FiCalendar aria-hidden="true" />
              {isCoordinationArticle ? 'לבירור התאמה ראשוני עם שירה' : 'לקביעת פגישה עם שירה'}
            </Link>
            <a href={isCoordinationArticle ? `https://wa.me/${SITE_CONFIG.contact.whatsapp}?text=${encodeURIComponent(PARENTING_COORDINATION_WHATSAPP_MESSAGE)}` : SITE_CONFIG.links.whatsapp} className={styles.whatsappBtn}>
              <FaWhatsapp aria-hidden="true" />
              לכתיבה לשירה בוואטסאפ
            </a>
          </div>
        </section>
      </div>
    </article>
  );
};

export default BlogPost;
