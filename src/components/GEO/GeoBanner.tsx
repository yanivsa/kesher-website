import React from 'react';
import styles from './GeoBanner.module.css';

const GeoBanner: React.FC = () => {
  return (
    <div className={styles.banner}>
      <div className="container">
        <p>
          📍 <strong>באשדוד ובאונליין</strong> · ייעוץ זוגי, הדרכת הורים וגישור
        </p>
      </div>
    </div>
  );
};

export default GeoBanner;
