export interface ArticleNextStepInput {
  id: string;
  title: string;
  category: string;
  subcategory?: string;
  tags?: string[];
  excerpt?: string;
}

export interface ArticleNextStep {
  showConflictLeadMagnet: boolean;
  eyebrow: string;
  title: string;
  description: string;
  primaryLink: {
    to: string;
    label: string;
    isExternalOrStatic?: boolean;
  };
  secondaryLink?: {
    to: string;
    label: string;
  };
}

const CONFLICT_KEYWORDS = /ריב|מריב|ויכוח|הסלמ|כעס|צעק|שתיקה|הימנעות מריב|ביקורת|התגוננות|מעגל|פיצוץ|תקשורת/;
const COUPLES_CATEGORY = /^(זוגיות|ייעוץ זוגי)$/;
const PARENTING_CATEGORY = /^(הדרכת הורים|הנחיית הורים)$/;
const FAMILY_RELATIONS_KEYWORDS = /אחים|משפחה|משפחתי|סבתא|סבא|חמות|קשרים|מעגל משפחתי|פרק ב/;

export function getArticleNextStep(post: ArticleNextStepInput): ArticleNextStep {
  const tagsText = Array.isArray(post.tags) ? post.tags.join(' ') : '';
  const context = `${post.category} ${post.subcategory ?? ''} ${post.title} ${tagsText}`;

  if (post.id === 'relationship-code-7500' || post.id === 'silent-treatment-emotional-distance-repair') {
    return {
      showConflictLeadMagnet: false,
      eyebrow: 'צעד קטן לשיחה בטוחה',
      title: 'להבחין בין הפסקה מוסכמת לבין ניתוק ממושך',
      description: 'אפשר לומר שצריך הפסקה ולתאם מתי חוזרים לדבר. שתיקה יכולה לנבוע מסיבות שונות; אין להסיק ממנה כוונה או אבחנה. כאשר יש פחד, איומים או שימוש בשתיקה כאמצעי כפייה, בטיחות קודמת לתרגול זוגי.',
      primaryLink: { to: '/tools/conflict-cycle', label: 'תרגול תגובות במעגל המריבות' },
      secondaryLink: { to: '/services/couples', label: 'על ייעוץ זוגי' },
    };
  }
  if (post.id === 'gifted-test-first-emotional-preparation-parents') {
    return {
      showConflictLeadMagnet: false,
      eyebrow: 'המשך מעשי',
      title: 'להתכונן למבחן בלי להעמיס על הילד',
      description: 'נסו להפריד בשיחה בין התוצאה לבין המאמץ והסקרנות של הילד. אם החשש מהמבחן משפיע על השגרה, אפשר לברר כלים מותאמים למשפחה.',
      primaryLink: { to: '/services/gifted-parenting', label: 'הדרכת הורים לילדים מחוננים' },
      secondaryLink: { to: '/services/parenting', label: 'על הדרכת הורים' },
    };
  }
  if (['20-second-hug-relationship-stress', 'roommates-syndrome-emotional-distance-marriage', 'marriage-hack-7-minutes'].includes(post.id)) {
    return {
      showConflictLeadMagnet: false,
      eyebrow: 'מצעד קטן לשיחה משותפת',
      title: 'להחזיר זמן וקשר לשגרת היום',
      description: 'בחרו רגע קצר שבו שניכם פנויים לדבר, בלי מסכים ובלי לנסות לפתור הכול בבת אחת. קרבה גופנית רק אם היא רצויה לשניכם. אם הריחוק נמשך, אפשר לברר יחד מה מתאים לכם.',
      primaryLink: { to: '/services/couples', label: 'על ייעוץ זוגי באשדוד ובזום' },
      secondaryLink: { to: '/tools/couple-balance', label: 'תרגיל איזון בזוגיות' },
    };
  }
  if (post.category === 'תיאום הורי') {
    return {
      showConflictLeadMagnet: false,
      eyebrow: 'המשך מתאים לנושא',
      title: 'לברר התאמה ומסגרת לתיאום הורי',
      description: 'לפני תחילת תיאום הורי בודקים התאמה, בטיחות ומסגרת עבודה ברורה. אפשר לקרוא על התהליך או לפנות במסלול הייעודי.',
      primaryLink: {
        to: '/services/parenting-coordination',
        label: 'לעמוד התיאום ההורי',
      },
      secondaryLink: {
        to: '/blog/category/parenting-coordination',
        label: 'למדריכים נוספים בתיאום הורי',
      },
    };
  }

  if (post.category === 'כלכלת המשפחה') {
    return {
      showConflictLeadMagnet: false,
      eyebrow: 'כלי מעשי להמשך בבית',
      title: 'להפוך את שיחת הכסף להסכמה רגועה',
      description: 'אפשר להוריד דף עבודה להדפסה לשיחת הכסף הזוגית או לבחון יחד ליווי כלכלי לזוגות ומשפחות.',
      primaryLink: {
        to: '/downloads/financial/money-conversation-worksheet.html',
        label: 'לדף העבודה: שיחת הכסף הזוגית',
        isExternalOrStatic: true,
      },
      secondaryLink: {
        to: '/services/family-financial-guidance',
        label: 'על ליווי כלכלי למשפחה',
      },
    };
  }

  if (post.category === 'גישור' || post.category === 'גישור משפחתי') {
    return {
      showConflictLeadMagnet: false,
      eyebrow: 'המשך מתאים לנושא',
      title: 'בניית הסכמות במרחב ניטרלי ומכבד',
      description: 'אפשר לקרוא עוד על אופן עבודת הגישור, או לפנות לבירור קצר אם התהליך מתאים למצב שלכם.',
      primaryLink: {
        to: '/services/mediation',
        label: 'לעמוד הגישור',
      },
      secondaryLink: {
        to: '/contact?service=mediation',
        label: 'לפנייה בנושא גישור',
      },
    };
  }

  if (PARENTING_CATEGORY.test(post.category)) {
    if (post.id === 'exam-anxiety-children-coping-tools') {
      return {
        showConflictLeadMagnet: false,
        eyebrow: 'צעד מעשי לפני מבחן',
        title: 'להכין שגרה קצרה במקום עוד מבחן בבית',
        description: 'בחרו יחד זמן קצר לתרגול, ארגנו ציוד מראש ושאלו מה יכול לעזור אם הילד נתקע בשאלה. אחרי המבחן דברו על מה שעזר, לא רק על הציון. חשש מתמשך שפוגע בשינה, בהגעה לבית הספר או בתפקוד מצריך בירור מקצועי מתאים.',
        primaryLink: { to: '/services/parenting', label: 'על הדרכת הורים' },
        secondaryLink: { to: '/blog/productive-failure-parents-learning-resilience', label: 'לתמוך בילד בזמן למידה מאתגרת' },
      };
    }
    if (post.id === 'guidance-75a5ccf5-189') {
      return {
        showConflictLeadMagnet: false,
        eyebrow: 'תרגול שיתוף פעולה',
        title: 'לבחור בקשה אחת שאפשר לנסח אחרת',
        description: 'במקום רשימת הוראות ברגע לחוץ, פנו לילד בשמו, תארו פעולה אחת שאפשר לבצע עכשיו והציעו בחירה אמיתית כשיש מרחב לכך. בדקו אם השינוי עוזר, והתאימו את הציפיות לגיל ולמצב.',
        primaryLink: { to: '/services/parenting', label: 'על הדרכת הורים וגבולות' },
        secondaryLink: { to: '/blog/bedtime-delay-tactics-parenting-boundaries', label: 'דוגמה מגבולות בשעת ההשכבה' },
      };
    }
    if (['potty-training-toddlers', 'potty-training-regression', 'potty-training-age-3-problems', 'potty-training-age-4', 'nighttime-potty-training', 'toilet-fear-children', 'stool-withholding-potty-training'].includes(post.id)) {
      return {
        showConflictLeadMagnet: false,
        eyebrow: 'המשך לפי נושא המאמר',
        title: 'כשהגמילה הופכת למאבק שחוזר בבית',
        description: 'אם הקושי נמשך, אפשר לבחון את השגרה והתגובות בבית במסגרת הדרכת הורים לגיל הרך. כאב או עצירות מצריכים בירור רפואי.',
        primaryLink: { to: '/parenting-guidance-early-childhood', label: 'על הדרכת הורים לגיל הרך' },
        secondaryLink: { to: '/parenting-guidance-ashdod', label: 'הדרכת הורים באשדוד' },
      };
    }
    if (['adhd-demand-avoidance-parenting', 'adhd-hyperfocus-screen-time-transitions', 'adhd-morning-routine'].includes(post.id)) {
      return {
        showConflictLeadMagnet: false,
        eyebrow: 'המשך לפי נושא המאמר',
        title: 'כלים להורים לילדים עם קשיי קשב',
        description: 'אפשר לקרוא על הדרכת הורים המותאמת לשגרת המשפחה ולקשיי התארגנות ומעברים, לצד מענה רפואי או טיפולי לפי הצורך.',
        primaryLink: { to: '/parenting-adhd-ashdod', label: 'על הדרכת הורים ל-ADHD' },
        secondaryLink: { to: '/faq/parent-guidance-adhd-child', label: 'מה כוללת הדרכת הורים?' },
      };
    }
    if (FAMILY_RELATIONS_KEYWORDS.test(context)) {
      return {
        showConflictLeadMagnet: false,
        eyebrow: 'תרגול קצר במעבדת הקשר',
        title: 'לראות את מפת הקשרים בבית מזווית רגועה',
        description: 'תרגיל אינטראקטיבי קצר ללא הרשמה שעוזר לזהות איפה נוצר חיכוך בין בני המשפחה ואיפה יש נקודות חיבור.',
        primaryLink: {
          to: '/tools/family-connections',
          label: 'למפת הקשרים במשפחה',
        },
        secondaryLink: {
          to: '/services/parenting',
          label: 'עוד על הדרכת הורים',
        },
      };
    }

    return {
      showConflictLeadMagnet: false,
      eyebrow: 'תרגול קצר במעבדת הקשר',
      title: 'תרגול ויסות רגשי לרגעים מאתגרים בבית',
      description: 'כלי קצר ואינטראקטיבי ללא הרשמה שעוזר לעצור רגע של עומס או התפרצות ולבחור תגובה הורית שקטה וברורה.',
      primaryLink: {
        to: '/tools/emotional-regulation',
        label: 'לתרגול ויסות רגשי',
      },
      secondaryLink: {
        to: '/services/parenting',
        label: 'עוד על הדרכת הורים',
      },
    };
  }

  if (COUPLES_CATEGORY.test(post.category) && CONFLICT_KEYWORDS.test(context)) {
    return {
      showConflictLeadMagnet: true,
      eyebrow: 'תרגול קצר במעבדת הקשר',
      title: 'לזהות את מעגל המריבות לפני ההסלמה',
      description: 'אפשר לנסות את תרגול מעגל המריבות ללא הרשמה, או להוריד את המדריך הקצר לעצירת הסלמה בזמן ריב.',
      primaryLink: {
        to: '/tools/conflict-cycle',
        label: 'לתרגול מעגל המריבות',
      },
      secondaryLink: {
        to: '/services/couples',
        label: 'עוד על ייעוץ זוגי',
      },
    };
  }

  return {
    showConflictLeadMagnet: false,
    eyebrow: 'תרגול קצר במעבדת הקשר',
    title: 'להכיר את הדפוס שנוצר בזוגיות',
    description: 'תרגיל אינטראקטיבי קצר ללא הרשמה לזיהוי דפוסי התגובה במצבים חוזרים בקשר, ובחירה בצעד קטן אחר.',
    primaryLink: {
      to: '/tools/conflict-cycle',
      label: 'לתרגול מעגל המריבות',
    },
    secondaryLink: {
      to: '/services/couples',
      label: 'עוד על ייעוץ זוגי',
    },
  };
}
