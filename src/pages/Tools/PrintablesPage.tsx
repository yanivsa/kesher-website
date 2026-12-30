import { useState } from 'react';
import { printableDownloadName } from '../../features/printables/downloadName';
import CardDeck from '../../features/printables/CardDeck';
import { Link, useParams } from 'react-router-dom';
import MetaTags from '../../components/SEO/MetaTags';
import NotFound from '../NotFound/NotFound';
import { filterPrintables, getPrintable, printablePath, publishedPrintables } from '../../features/printables/registry';
import { trackPrintable, usePrintableView } from '../../features/printables/analytics';
import styles from '../../features/kesher-lab/core/Lab.module.css';
import library from './PrintablesPage.module.css';

export default function PrintablesPage() {
  const { slug } = useParams();
  return slug ? <PrintableDetail slug={slug}/> : <PrintableHub/>;
}

function PrintableHub() {
  usePrintableView('hub');
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('');
  if (!publishedPrintables.length) return <NotFound/>;
  const categories = [...new Set(publishedPrintables.map(p => p.category))];
  const items = filterPrintables(publishedPrintables, category, query);
  return <div className={styles.page} dir="rtl">
    <MetaTags title="דפי עבודה להדפסה בחינם – ארגז הכלים של קשר" description="כלים מעשיים בעברית לזוגות ולהורים: דפי עבודה, טבלאות מעקב ולוחות שגרה להורדה ולהדפסה ללא הרשמה." canonical="https://kesher.saharoni.com/tools/printables"/>
    <Link to="/tools">חזרה למעבדת הקשר</Link>
    <header className={styles.hero}><span className={styles.eyebrow}>קשר | שירה סהרוני</span><p>ייעוץ זוגי, הדרכת הורים וגישור</p><h1>ארגז הכלים של קשר</h1><p>דפי עבודה וכלים מעשיים לשימוש בבית, בחינם וללא הרשמה.</p></header>
    <div className={library.filters}><label>חיפוש כלי<input type="search" value={query} onChange={e=>setQuery(e.target.value)} placeholder="למשל שגרת בוקר"/></label><label>תחום<select value={category} onChange={e=>setCategory(e.target.value)}><option value="">כל התחומים</option>{categories.map(c=><option key={c}>{c}</option>)}</select></label></div>
    <p role="status">{items.length} כלים</p>
    <div className={library.grid}>{items.map(p=><article key={p.slug} className={library.card}><Link to={printablePath(p.slug)}><img src={p.preview} alt={'תצוגה מקדימה: '+p.title} width="320" height="450" loading="lazy"/></Link><div className={library.body}><p className={styles.caption}>{p.category} · {p.pages} עמודים · PDF</p><h2><Link to={printablePath(p.slug)}>{p.title}</Link></h2><p>{p.description}</p><p>{p.audience}</p><a className={styles.cta} href={p.pdf} download={printableDownloadName(p.slug,p.title)} onClick={()=>trackPrintable('printable_download_click',p.slug,'hub')}>הורדת PDF בחינם</a></div></article>)}</div>
    {!items.length && <p>לא נמצאו כלים מתאימים. נסו חיפוש אחר או בחרו תחום אחר.</p>}
  </div>;
}

function PrintableDetail({slug}:{slug:string}) {
  usePrintableView(slug);
  const p = getPrintable(slug);
  if(!p) return <NotFound/>;
  const canonical = 'https://kesher.saharoni.com'+printablePath(p.slug);
  return <div className={styles.page} dir="rtl">
    <MetaTags title={p.title} description={p.description} canonical={canonical} image={p.preview}/>
    <Link to="/tools/printables">חזרה לארגז הכלים</Link>
    <header className={styles.hero}><span className={styles.eyebrow}>קשר | שירה סהרוני</span><h1>{p.title}</h1><p>{p.description}</p><p>{p.audience} · {p.minutes} דקות · {p.pages} עמודים · {Math.ceil(p.bytes/1024)} KB</p><a className={styles.cta} href={p.pdf} download={printableDownloadName(p.slug,p.title)} onClick={()=>trackPrintable('printable_download_click',p.slug,'detail')}>הורדת PDF בחינם</a><p>ללא הרשמה וללא מסירת מידע אישי.</p></header>
    <img className={library.preview} src={p.preview} width="320" height="450" alt={'תצוגה מקדימה: '+p.title}/>
    <section><h2>איך משתמשים בכלי?</h2><ol>{p.instructions.map((s,i)=><li key={i}>{s}</li>)}</ol></section>
    {p.cards && p.cards.length>0 && <CardDeck key={p.slug} cards={p.cards}/>}
    <section><h2>גרסה נגישה לקריאה</h2>{p.sections.map((s,i)=><section key={i}><h3>{s.heading}</h3><p className={library.sectionText}>{s.text}</p></section>)}</section>
    <section><h2>להעמקה</h2><p><Link to={p.article} onClick={()=>trackPrintable('printable_related_click',p.slug,'article')}>{p.articleLabel}</Link> · <Link to={p.service} onClick={()=>trackPrintable('printable_related_click',p.slug,'service')}>{p.serviceLabel}</Link></p><h3>מקורות מקצועיים</h3><ul>{p.sources.map(s=><li key={s.url}><a href={s.url}>{s.label}</a></li>)}</ul><p className={styles.caption}>גרסה {p.version} · עדכון {p.updatedAt} · בדיקה מקצועית: {p.review.reviewer}</p><p>הכלי למידע ולתרגול כללי בלבד, ואינו מחליף ייעוץ מקצועי מותאם.</p></section>
  </div>;
}
