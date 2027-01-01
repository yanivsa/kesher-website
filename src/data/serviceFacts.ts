const STANDARD_PRICE_ILS = 500;
const STANDARD_DURATION_MINUTES = 50;

export const SERVICE_FACTS = {
  standardPriceAmount: STANDARD_PRICE_ILS,
  standardCurrency: 'ILS',
  standardDuration: `${STANDARD_DURATION_MINUTES} דקות`,
  standardPrice: `${STANDARD_PRICE_ILS} ₪ כולל מע״מ`,
  locationShort: 'באשדוד ובאונליין',
  locationOptions: 'באשדוד או בזום',
  standardSummaryLine: `${STANDARD_DURATION_MINUTES} דקות · ${STANDARD_PRICE_ILS} ₪ כולל מע״מ · באשדוד או בזום`,
  appointmentCtaLabel: 'קביעת פגישת ייעוץ',
  financialTermsNote: 'ליווי כלכלי: משך הפגישה והעלות מבוררים מראש לפי צרכי המשפחה.',
  coordinationTermsNote: 'תיאום הורי: מתחיל בבירור התאמה ובטיחות לפני תחילת תהליך.',
} as const;
