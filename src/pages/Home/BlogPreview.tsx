import React from 'react';
import { Link } from 'react-router-dom';
import posts from '../../data/postSummaries.json';
import { getImageDimensions } from '../../data/imageDimensions';
import styles from './BlogPreview.module.css';

const sortedPosts = [...posts].sort(
  (a, b) => new Date(b.date).getTime() - new Date(a.date).getTime(),
);

const latestCouplesPost = sortedPosts.find(
  (post) => post.category === 'זוגיות' || post.category === 'ייעוץ זוגי',
);
const latestParentingPost = sortedPosts.find(
  (post) => post.category === 'הדרכת הורים' || post.category === 'הנחיית הורים',
);

const curatedPosts = [latestCouplesPost, latestParentingPost].filter(
  (post): post is (typeof posts)[number] => Boolean(post),
);

const BlogPreview: React.FC = () => {
  return (
    <section id="blog" className={styles.blog}>
      <div className="container">
        <div className={styles.header}>
          <h2 className={styles.title}>מהבלוג ומעבדת הקשר</h2>
          <Link to="/blog" className={styles.viewAll}>לכל המאמרים ←</Link>
        </div>
        <div className={styles.grid}>
          {curatedPosts.map((post) => (
            <article key={post.id} className={styles.card}>
              {post.image && (
                <Link to={`/blog/${post.id}`} className={styles.imageLink} aria-label={post.title}>
                  <div className={styles.imageWrapper}>
                    <img
                      src={post.image}
                      alt={('imageAlt' in post && typeof post.imageAlt === 'string') ? post.imageAlt : post.title}
                      className={styles.postImage}
                      loading="lazy"
                      {...getImageDimensions(post.image)}
                    />
                    <span className={styles.category} aria-hidden="true">
                      {post.category === 'הנחיית הורים' ? 'הדרכת הורים' : post.category}
                    </span>
                  </div>
                </Link>
              )}
              <div className={styles.content}>
                {!post.image && (
                  <span className={styles.categoryNoImage}>
                    {post.category === 'הנחיית הורים' ? 'הדרכת הורים' : post.category}
                  </span>
                )}
                <h3 className={styles.postTitle}>
                  <Link to={`/blog/${post.id}`} className={styles.titleLink}>
                    {post.title}
                  </Link>
                </h3>
                <p className={styles.excerpt}>{post.excerpt}</p>
                <Link to={`/blog/${post.id}`} className={styles.readMore} aria-label={`קרא עוד על ${post.title}`}>קרא עוד</Link>
              </div>
            </article>
          ))}
          <article className={styles.card}>
            <div className={styles.content}>
              <span className={styles.categoryNoImage}>מעבדת הקשר · תרגול מעשי</span>
              <h3 className={styles.postTitle}>
                <Link to="/tools/conflict-cycle" className={styles.titleLink}>
                  לזהות את מעגל המריבות לפני שהשיחה מתלהטת
                </Link>
              </h3>
              <p className={styles.excerpt}>
                תרגיל אינטראקטיבי קצר ללא הרשמה שעוזר לזהות מה מפעיל את הדפוס החוזר בזוגיות ולתרגל תגובה אחרת כבר היום.
              </p>
              <Link to="/tools/conflict-cycle" className={styles.readMore}>לתרגול האינטראקטיבי ←</Link>
            </div>
          </article>
        </div>
      </div>
    </section>
  );
};

export default BlogPreview;
