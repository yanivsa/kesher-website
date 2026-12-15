import styles from './OriginalLecture.module.css';

const lectures = {
  adhd: {
    title: 'הורים כזרקור ומגדלור: לגדל ילד עם ADHD',
    context: 'מתוך הרצאה של שירה סהרוני במרכז מהו״ת אשדוד.',
    description: 'היכרות עם גישה הורית שמבקשת לזהות את החוזקות של הילד לצד הקשיים, ולהעניק תמיכה והכוונה המתאימות לו.',
    source: '/videos/shira_mahut_ashdod.mp4',
    poster: '/images/lectures/shira_lecture_ashdod_podium.jpg',
    anchor: 'adhd-lecture',
  },
  family: {
    title: 'להיות מגדלור בעת סערה: הנחיית הורים וחוסן משפחתי',
    context: 'מתוך הדרכה מקצועית למנחי הורים מאת שירה סהרוני.',
    description: 'מבט על תפקיד ההורים כעוגן למשפחה בשגרה ובתקופות של שינוי וקושי.',
    source: '/videos/shira_revava.mp4',
    poster: '/images/lectures/shira_lecture_revava_smile.jpg',
    anchor: 'family-lecture',
  },
} as const;

export default function OriginalLecture({topic}: {topic: keyof typeof lectures}) {
  const lecture = lectures[topic];
  const headingId = 'original-lecture-' + topic;
  return <section className={styles.section} aria-labelledby={headingId}>
    <div className="container">
      <div className={styles.card}>
        <div className={styles.copy}>
          <h2 id={headingId}>{lecture.title}</h2>
          <p>{lecture.context}</p>
          <p>{lecture.description}</p>
          <a href={'/lectures#'+lecture.anchor}>לפרטים נוספים על ההרצאה</a>
        </div>
        <video data-original-lecture={topic} controls playsInline preload="none" poster={lecture.poster} aria-labelledby={headingId} className={styles.video}>
          <source src={lecture.source} type="video/mp4" />
          <a href={lecture.source}>פתיחת קובץ ההרצאה</a>
        </video>
      </div>
    </div>
  </section>;
}
