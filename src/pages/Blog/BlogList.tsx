import React, { useState, useMemo } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import MetaTags from '../../components/SEO/MetaTags';
import SchemaOrg from '../../components/SEO/SchemaOrg';
import { SITE_CONFIG } from '../../constants/siteConfig';
import posts from '../../data/postSummaries.json';
import { getFinancialArchiveSlot, getEditorialArchiveSortDate } from '../../data/financialGuidanceArchive';
import { getImageDimensions } from '../../data/imageDimensions';
import { spreadParentingCoordinationBatch } from '../../utils/spreadParentingCoordinationBatch';
import styles from './BlogList.module.css';

const PAGE_SIZE = 18;

const normalizeCategory = (category: string) => {
  if (category === 'הנחיית הורים') return 'הדרכת הורים';
  if (category === 'ייעוץ זוגי') return 'זוגיות';
  if (category === 'גישור משפחתי') return 'גישור';
  return category;
};
const isParentingCategory = (category: string) => normalizeCategory(category) === 'הדרכת הורים';

const PREFERRED_CATEGORY_ORDER = ['הכל', 'זוגיות', 'הדרכת הורים', 'גישור', 'תיאום הורי', 'כלכלת המשפחה'];
const rawCategories = Array.from(new Set(posts.map(p => normalizeCategory(p.category))));
const CATEGORIES = [
  ...PREFERRED_CATEGORY_ORDER.filter(cat => cat === 'הכל' || rawCategories.includes(cat)),
  ...rawCategories.filter(cat => !PREFERRED_CATEGORY_ORDER.includes(cat)),
];


const schemaData = {
  "@context": "https://schema.org",
  "@graph": [
    {
      "@type": "CollectionPage",
      "@id": `${SITE_CONFIG.url}/blog/#webpage`,
      "url": `${SITE_CONFIG.url}/blog`,
      "name": "מאמרים וקריאה מעשירה",
      "description": "מאמרים מקצועיים, תובנות וכלים מעשיים בנושאי ייעוץ זוגי, הדרכת הורים, תקשורת, גבולות ופתרון מחלוקות במשפחה.",
      "isPartOf": {
        "@id": `${SITE_CONFIG.url}/#website`
      }
    },
    {
      "@type": "Blog",
      "@id": `${SITE_CONFIG.url}/blog/#blog`,
      "url": `${SITE_CONFIG.url}/blog`,
      "name": "מאמרים וקריאה מעשירה",
      "description": "מאמרים מקצועיים, תובנות וכלים מעשיים בנושאי ייעוץ זוגי, הדרכת הורים, תקשורת, גבולות ופתרון מחלוקות במשפחה.",
      "publisher": {
        "@id": `${SITE_CONFIG.url}/#business`
      },
      "mainEntityOfPage": {
        "@id": `${SITE_CONFIG.url}/blog/#webpage`
      }
    },
    {
      "@type": "BreadcrumbList",
      "@id": `${SITE_CONFIG.url}/blog#breadcrumb`,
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
        }
      ]
    }
  ]
};

const BlogList: React.FC = () => {
  const [searchParams, setSearchParams] = useSearchParams();
  const [selectedCategory, setSelectedCategory] = useState('הכל');
  const [selectedSubcategory, setSelectedSubcategory] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState('');

  const resetPageParam = () => {
    if (searchParams.has('page')) {
      const next = new URLSearchParams(searchParams);
      next.delete('page');
      setSearchParams(next, { replace: true });
    }
  };

  const handleCategorySelect = (category: string) => {
    setSelectedCategory(category);
    setSelectedSubcategory(null);
    resetPageParam();
  };

  const handleSubcategorySelect = (sub: string) => {
    setSelectedSubcategory((current) => (current === sub ? null : sub));
    resetPageParam();
  };

  const handleSearchChange = (value: string) => {
    setSearchQuery(value);
    resetPageParam();
  };

  const handleResetFilters = () => {
    setSelectedCategory('הכל');
    setSelectedSubcategory(null);
    setSearchQuery('');
    resetPageParam();
  };

  // Combine categories and subcategories for filter tags
  const subcategoriesMap = useMemo(() => {
    const map = new Map<string, Set<string>>();
    posts.forEach(p => {
      if ('subcategory' in p && p.subcategory) {
        const category = normalizeCategory(p.category);
        if (!map.has(category)) {
          map.set(category, new Set());
        }
        map.get(category)!.add(p.subcategory);
      }
    });
    return map;
  }, []);

  const categoryFilteredPosts = useMemo(() => {
    return selectedCategory === 'הכל'
      ? posts
      : posts.filter(post => {
          const matchesPrimary = normalizeCategory(post.category) === selectedCategory;
          if (!matchesPrimary) return false;
          if (!selectedSubcategory) return true;
          return 'subcategory' in post && post.subcategory === selectedSubcategory;
        });
  }, [selectedCategory, selectedSubcategory]);

  const filteredPosts = useMemo(() => {
    const trimmedQuery = searchQuery.trim().toLowerCase();

    const matchingPosts = trimmedQuery === ''
      ? categoryFilteredPosts
      : categoryFilteredPosts.filter(post =>
          post.title.toLowerCase().includes(trimmedQuery) ||
          post.excerpt.toLowerCase().includes(trimmedQuery) ||
          (('subcategory' in post && post.subcategory) ? post.subcategory.toLowerCase().includes(trimmedQuery) : false)
        );

    // Editorial archive order only; original publication dates remain untouched.
    return [...matchingPosts].sort((a, b) =>
      getEditorialArchiveSortDate(b.id, b.date).localeCompare(getEditorialArchiveSortDate(a.id, a.date))
      || b.date.localeCompare(a.date)
    );
  }, [categoryFilteredPosts, searchQuery]);

  const isUnfilteredOverview = selectedCategory === 'הכל' && !selectedSubcategory && searchQuery.trim() === '';
  const orderedPosts = useMemo(
    () => isUnfilteredOverview ? spreadParentingCoordinationBatch(filteredPosts) : filteredPosts,
    [filteredPosts, isUnfilteredOverview],
  );

  const totalPages = Math.max(1, Math.ceil(orderedPosts.length / PAGE_SIZE));
  const parsedPage = Number.parseInt(searchParams.get('page') || '1', 10);
  const currentPage = Number.isFinite(parsedPage) && parsedPage >= 1
    ? Math.min(parsedPage, totalPages)
    : 1;
  const startIndex = (currentPage - 1) * PAGE_SIZE;
  const displayedPosts = orderedPosts.slice(startIndex, startIndex + PAGE_SIZE);
  const pageCanonical = currentPage > 1
    ? `${SITE_CONFIG.url}/blog?page=${currentPage}`
    : `${SITE_CONFIG.url}/blog`;
  const pageHref = (pageNumber: number) => (pageNumber <= 1 ? '/blog' : `/blog?page=${pageNumber}`);
  const activeSubcategories = selectedCategory !== 'הכל' && subcategoriesMap.has(selectedCategory)
    ? Array.from(subcategoriesMap.get(selectedCategory)!)
    : [];

  return (
    <div className={styles.page}>
      <MetaTags
        title={currentPage > 1 ? `מאמרים וקריאה מעשירה — עמוד ${currentPage} | שירה סהרוני` : 'מאמרים וקריאה מעשירה | שירה סהרוני — ייעוץ זוגי והדרכת הורים'}
        description="מאמרים מקצועיים, תובנות וכלים מעשיים בנושאי ייעוץ זוגי, הדרכת הורים, תקשורת, גבולות ופתרון מחלוקות במשפחה. שירה סהרוני, אשדוד."
        canonical={pageCanonical}
      />
      <SchemaOrg data={schemaData} />

      <main className={styles.main}>
        {/* Compact header: keep the articles visible high on the page */}
        <header className={styles.header}>
          <div className={styles.headerContent}>
            <h1 className={styles.title}>מאמרים וקריאה מעשירה</h1>
            <p className={styles.subtitle}>
              תובנות וכלים מהקליניקה — מחשבות וכלים מעשיים לחיים זוגיים ומשפחתיים.
            </p>
          </div>
        </header>

        {/* Search Bar */}
        <div className={styles.searchSection}>
          <div className={styles.searchWrapper}>
            <span className={styles.searchIcon} aria-hidden="true">🔍</span>
            <input
              type="text"
              className={styles.searchInput}
              placeholder="חיפוש לפי נושא או שאלה..."
              value={searchQuery}
              onChange={(e) => handleSearchChange(e.target.value)}
              aria-label="חיפוש מאמרים"
            />
            {searchQuery && (
              <button
                type="button"
                className={styles.clearSearch}
                onClick={() => handleSearchChange('')}
                aria-label="ניקוי חיפוש"
              >
                ✕
              </button>
            )}
          </div>
        </div>

        {/* Filter Categories */}
        <p><Link to="/blog/category/parenting-coordination">מדריכים בנושא תיאום הורי והורות לאחר פרידה</Link></p>
        <p><Link to="/blog/category/family-finances">מדריכים על כסף וזוגיות, ניהול תקציב וחינוך פיננסי במשפחה</Link></p>
        <div className={styles.filterSection}>
          <div className={styles.categoriesContainer} role="tablist" aria-label="סינון לפי נושא">
            {CATEGORIES.map((category) => (
              <button
                key={category}
                type="button"
                role="tab"
                aria-selected={selectedCategory === category && !selectedSubcategory}
                className={`${styles.categoryTab} ${selectedCategory === category ? styles.activeTab : ''}`}
                onClick={() => handleCategorySelect(category)}
              >
                {category}
              </button>
            ))}
          </div>
          {activeSubcategories.length > 0 && (
            <div className={styles.subcategoriesRow} role="tablist" aria-label={`תתי־נושאים ב${selectedCategory}`}>
              <button
                type="button"
                role="tab"
                aria-selected={!selectedSubcategory}
                className={`${styles.categoryTab} ${styles.subcategoryTab} ${!selectedSubcategory ? styles.activeTab : ''}`}
                onClick={() => {
                  setSelectedSubcategory(null);
                  resetPageParam();
                }}
              >
                הכול ב{selectedCategory}
              </button>
              {activeSubcategories.map((sub) => (
                <button
                  key={sub}
                  type="button"
                  role="tab"
                  aria-selected={selectedSubcategory === sub}
                  className={`${styles.categoryTab} ${styles.subcategoryTab} ${selectedSubcategory === sub ? styles.activeTab : ''}`}
                  onClick={() => handleSubcategorySelect(sub)}
                >
                  {sub}
                </button>
              ))}
            </div>
          )}
        </div>

        {/* Articles Grid */}
        <div className={styles.postsSummary}>
          <span>
            {filteredPosts.length === posts.length
              ? `מציג ${startIndex + 1}–${Math.min(startIndex + PAGE_SIZE, orderedPosts.length)} מתוך ${posts.length} מאמרים`
              : filteredPosts.length === 1
                ? 'נמצא מאמר אחד'
                : `נמצאו ${filteredPosts.length} מאמרים`}
          </span>
          {isUnfilteredOverview && (
            <span className={styles.topicMixNote}>תצוגה מגוונת לפי נושאים. תאריכי הפרסום המקוריים נשמרים.</span>
          )}
          {(selectedCategory !== 'הכל' || selectedSubcategory || searchQuery) && (
            <button
              type="button"
              className={styles.resetFilters}
              onClick={handleResetFilters}
            >
              איפוס סינונים
            </button>
          )}
        </div>

        {filteredPosts.some(post => getFinancialArchiveSlot(post.id)) && (
          <p className={styles.archiveExplanation}>
            במאמרי כלכלת המשפחה, ״מיקום בארכיון״ מציין סדר עריכתי בלבד — לא את מועד הפרסום.
            תאריך ״פורסם״ הוא מועד הפרסום האמיתי.
          </p>
        )}

        {displayedPosts.length > 0 ? (
          <>
            <div className={styles.grid}>
              {displayedPosts.map((post) => (
                <article key={post.id} className={styles.card}>
                  {post.image && (
                    <Link to={`/blog/${post.id}`} className={styles.imageLink} aria-label={post.title}>
                      <div className={styles.imageWrapper}>
                        <img
                          src={post.image}
                          alt={('imageAlt' in post && typeof post.imageAlt === 'string') ? post.imageAlt : post.title}
                          className={styles.image}
                          loading="lazy"
                          {...getImageDimensions(post.image)}
                        />
                        <span className={styles.categoryBadge} aria-hidden="true">
                          {isParentingCategory(post.category)
                            ? 'הדרכת הורים'
                            : (('subcategory' in post && post.subcategory) ? post.subcategory : normalizeCategory(post.category))}
                        </span>
                      </div>
                    </Link>
                  )}
                  <div className={styles.content}>
                    <div className={styles.meta}>
                      <time dateTime={post.date}>
                        {getFinancialArchiveSlot(post.id) ? 'פורסם: ' : ''}
                        {new Date(post.date).toLocaleDateString('he-IL', {
                          timeZone: 'UTC',
                          year: 'numeric',
                          month: 'long',
                          day: 'numeric',
                        })}
                      </time>
                      {getFinancialArchiveSlot(post.id) && (
                        <span className={styles.archiveSlot} data-editorial-archive-slot={getFinancialArchiveSlot(post.id)}>
                          מיקום בארכיון: {new Date(getFinancialArchiveSlot(post.id)!).toLocaleDateString('he-IL', {
                            timeZone: 'UTC',
                            year: 'numeric',
                            month: 'long',
                            day: 'numeric',
                          })}
                        </span>
                      )}
                    </div>

                    <h2 className={styles.cardTitle}>
                      <Link to={`/blog/${post.id}`} className={styles.titleLink}>
                        {post.title}
                      </Link>
                    </h2>

                    <p className={styles.excerpt}>{post.excerpt}</p>

                    <div className={styles.cardFooter}>
                      <Link to={`/blog/${post.id}`} className={styles.readMore} aria-label={`קרא עוד על ${post.title}`}>
                        קרא עוד ←
                      </Link>
                    </div>
                  </div>
                </article>
              ))}
            </div>
            {totalPages > 1 && (
              <nav className={styles.pagination} aria-label="דפדוף בין עמודי המאמרים">
                {currentPage > 1 && (
                  <Link to={pageHref(currentPage - 1)} className={styles.pageLink} rel="prev">
                    → עמוד קודם
                  </Link>
                )}
                <div className={styles.pageNumbers}>
                  {Array.from({ length: totalPages }, (_, index) => index + 1).map((pageNumber) => (
                    <Link
                      key={pageNumber}
                      to={pageHref(pageNumber)}
                      aria-current={pageNumber === currentPage ? 'page' : undefined}
                      className={`${styles.pageNumber} ${pageNumber === currentPage ? styles.activePageNumber : ''}`}
                    >
                      {pageNumber}
                    </Link>
                  ))}
                </div>
                {currentPage < totalPages && (
                  <Link to={pageHref(currentPage + 1)} className={styles.pageLink} rel="next">
                    עמוד הבא ←
                  </Link>
                )}
              </nav>
            )}
          </>
        ) : (
          <div className={styles.emptyState}>
            <div className={styles.emptyIcon}>🔍</div>
            <h3>לא נמצאו מאמרים תואמים</h3>
            <p>אפשר לנסות מילים אחרות או לאפס את הסינונים.</p>
            <button
              type="button"
              className={styles.emptyButton}
              onClick={handleResetFilters}
            >
              הצג את כל המאמרים
            </button>
          </div>
        )}
        {isUnfilteredOverview && currentPage === 1 && (
          <section className={styles.archive} aria-labelledby="archive-heading">
            <h2 id="archive-heading">ארכיון המאמרים לפי תחום</h2>
            <p>אפשר לפתוח תחום ולעבור ישירות למאמרים נוספים, גם בלי חיפוש או סינון.</p>
            {CATEGORIES.filter(category => category !== 'הכל').map(category => (
              <details key={category} className={styles.archiveGroup}>
                <summary>{category}</summary>
                <ul>{orderedPosts.filter(post => normalizeCategory(post.category) === category).map(post => (
                  <li key={post.id}><Link to={`/blog/${post.id}`}>{post.title}</Link></li>
                ))}</ul>
              </details>
            ))}
          </section>
        )}
      </main>
    </div>
  );
};

export default BlogList;
