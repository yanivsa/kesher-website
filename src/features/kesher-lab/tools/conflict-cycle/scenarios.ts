export type ResponseKind = 'escalate' | 'withdraw' | 'connect';
export interface ResponseOption { kind: ResponseKind; text: string; consequence: string }
export interface Scenario { id: string; title: string; situation: string; options: readonly ResponseOption[]; exercise: string }
const option = (kind: ResponseKind, text: string, consequence: string): ResponseOption => ({ kind, text, consequence });
export const scenarios: readonly Scenario[] = [
  { id: 'late-arrival', title: 'איחור ללא עדכון', situation: 'בן או בת הזוג הגיעו הביתה מאוחר בלי לעדכן אותך.', options: [
    option('escalate', 'תמיד רק על עצמך חושבים פה!', 'הכללה עלולה לעורר התגוננות במקום שיחה על האיחור.'),
    option('withdraw', 'לא אדבר על זה בכלל.', 'השתיקה עשויה להפחית מתח רגעי, אבל להשאיר את הדאגה ללא מענה.'),
    option('connect', 'דאגתי כשלא קיבלתי עדכון. אפשר להודיע בפעם הבאה?', 'תיאור הרגש ובקשה ממוקדת עשויים לפתוח שיחה על תיאום ציפיות.')
  ], exercise: 'נסחו יחד הודעה קצרה שתשלחו כשצפוי איחור.' },
  { id: 'chores', title: 'חלוקת מטלות', situation: 'בסוף יום עמוס נשארו מטלות רבות בבית, והרגשת שהאחריות נופלת עליך.', options: [
    option('connect', 'אני מרגיש עומס. אפשר לחלק בינינו את שתי המטלות שנותרו?', 'בקשה קונקרטית עשויה להקל על גיבוש הסכמה.'),
    option('escalate', 'בבית הזה רק אני עושה משהו!', 'הכללה עלולה להפוך את הדיון לוויכוח על מי עובד יותר.'),
    option('withdraw', 'אעשה הכול לבד ולא אגיד דבר.', 'המשימות עשויות להסתיים, אך התסכול עלול להישאר.')
  ], exercise: 'בחרו מטלה אחת והגדירו מי אחראי עליה מתחילתה ועד סופה.' },
  { id: 'phone', title: 'הטלפון בזמן שיחה', situation: 'בזמן שניסית לשתף משהו חשוב, בן או בת הזוג המשיכו להסתכל בטלפון.', options: [
    option('withdraw', 'כבר לא משנה, אשמור את זה לעצמי.', 'השיחה עשויה להיפסק בלי שהצורך בהקשבה יהיה ברור.'),
    option('connect', 'חשוב לי לשתף אותך. אפשר לשים את הטלפון בצד לכמה דקות?', 'בקשה תחומה עשויה לאפשר רגע של תשומת לב משותפת.'),
    option('escalate', 'הטלפון יותר חשוב ממני!', 'האשמה עלולה להסיט את השיחה מהצורך בהקשבה.')
  ], exercise: 'הסכימו על זמן קצר ללא מסכים, כשנוח לשניכם.' },
  { id: 'parenting', title: 'מחלוקת בחינוך הילדים', situation: 'אתם לא מסכימים כיצד להגיב כשהילד מסרב לכלל שסיכמתם עליו.', options: [
    option('escalate', 'אתם תמיד הורסים את כל מה שאני מנסה ללמד!', 'האשמה עלולה להחריף את המחלוקת ולהקשות על תיאום.'),
    option('connect', 'נראה שיש לנו שתי דעות. נדבר בפרטיות ונבחר תגובה משותפת?', 'דחיית הדיון לזמן מתאים עשויה לאפשר הקשבה ותיאום.'),
    option('withdraw', 'מבחינתי שכל אחד יחליט לבד.', 'הפער עשוי להישאר ולהקשות על יצירת כלל ברור.')
  ], exercise: 'הגדירו מטרה הורית אחת משותפת לפני בחירת דרך פעולה.' },
  { id: 'distance', title: 'ריחוק רגשי', situation: 'לאחר כמה ימים עמוסים חסרה לך תחושת הקרבה ביניכם.', options: [
    option('withdraw', 'אחכה עד שהצד השני ייזום.', 'ייתכן ששניכם תחכו, בלי לדעת מה חסר לאחר.'),
    option('escalate', 'כבר לא אכפת לך ממני!', 'קביעה לגבי רגשות האחר עלולה לעורר התגוננות.'),
    option('connect', 'אני מתגעגע לזמן שלנו יחד. מתי נוכל לשבת בלי הסחות?', 'ביטוי הצורך והזמנה פתוחה עשויים ליצור הזדמנות לקרבה.')
  ], exercise: 'בחרו זמן אחד השבוע לפעילות קצרה ששניכם נהנים ממנה.' }
];
export const professionalSources = [
  { title: 'Utah State University Extension – Communication that Works', url: 'https://extension.usu.edu/relationships/faq/communication-that-works' },
  { title: 'The Gottman Institute – Soften Your Start-Up', url: 'https://www.gottman.com/blog/softening-startup/' },
  { title: 'Utah State University Extension – Negotiated Time-Outs', url: 'https://extension.usu.edu/relationships/faq/managing-conflict-with-negotiated-time-outs' }
] as const;
export function constructiveOption(scenario: Scenario): ResponseOption | undefined {
  return scenario.options.find(option => option.kind === 'connect');
}
