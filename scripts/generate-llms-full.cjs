const fs = require('fs');
const path = require('path');

const llmsPath = path.join(__dirname, '../public/llms.txt');
const outputPath = path.join(__dirname, '../public/llms-full.txt');
const { isPublishable } = require('./content-policy.cjs');
const { loadPosts } = require('./load-posts.cjs');
const { loadFaqs } = require('./load-faqs.cjs');

// 1. Read llms.txt
let fullContent = fs.readFileSync(llmsPath, 'utf8');

// 2. Add FAQs (loaded directly from src/data/faqs.ts)
fullContent += '\n\n## שאלות ותשובות מפורטות (FAQ)\n\n';
const faqs = loadFaqs();
faqs.forEach((faq) => {
  const faqUrl = faq.slug ? `https://kesher.saharoni.com/faq/${faq.slug}` : 'https://kesher.saharoni.com/faq';
  const body = Array.isArray(faq.longAnswer) && faq.longAnswer.length > 0
    ? faq.longAnswer.join('\n\n')
    : faq.answer;
  fullContent += `### [${faq.question}](${faqUrl})\nקטגוריה: ${faq.category}\n\n${body}\n\n`;
});


// Add Service Pages Content
fullContent += '## עמודי שירות מפורטים (Detailed Services)\n\n';
const services = [
  { name: 'הדרכת הורים בגן יבנה ובשפלה', url: '/parenting-guidance-gan-yavne-shfela', path: path.join(__dirname, '../src/pages/Services/Parenting/GanYavneParentingPage.tsx') },
  { name: 'הדרכת הורים לילד עם רגישות גבוהה', url: '/highly-sensitive-child-parenting', path: path.join(__dirname, '../src/pages/Services/Parenting/SensitiveChildParentingPage.tsx') },
  { name: 'ליווי כלכלי לזוגות ומשפחות', url: '/services/family-financial-guidance', path: path.join(__dirname, '../src/pages/Services/FinancialGuidance/FinancialGuidancePage.tsx') },
  { name: 'ייעוץ זוגי', url: '/services/couples', path: path.join(__dirname, '../src/pages/Services/Couples/CouplesCounseling.tsx') },
  { name: 'הדרכת הורים', url: '/services/parenting', path: path.join(__dirname, '../src/pages/Services/Parenting/ParentingGuidance.tsx') },
  { name: 'גישור', url: '/services/mediation', path: path.join(__dirname, '../src/pages/Services/Mediation/MediationPage.tsx') },
  { name: 'גישור זוגי באשדוד', url: '/couples-mediation-ashdod', path: path.join(__dirname, '../src/pages/Landing/CouplesMediationAshdod/CouplesMediationAshdodPage.tsx') },
  { name: 'תיאום הורי', url: '/services/parenting-coordination', path: path.join(__dirname, '../src/pages/Services/ParentingCoordination/ParentingCoordinationPage.tsx') },
  { name: 'הנחיית הורים לילדים מחוננים', url: '/services/gifted-parenting', path: path.join(__dirname, '../src/pages/Services/Gifted/GiftedParentingPage.tsx') },
  { name: 'משפחות עולים ותושבים חוזרים', url: '/services/aliyah-families', path: path.join(__dirname, '../src/pages/Services/Aliyah/AliyahFamiliesPage.tsx') },
  { name: 'ייעוץ זוגי לעולים ולזוגות ברילוקיישן', url: '/services/couples-aliyah-relocation', path: path.join(__dirname, '../src/pages/Services/Relocation/CouplesAliyahRelocationPage.tsx') },
  { name: 'הכנה לנישואים וליווי בשנה הראשונה', url: '/services/premarital-first-year', path: path.join(__dirname, '../src/pages/Services/Premarital/PremaritalFirstYearPage.tsx') },
  { name: 'ייעוץ במצבי רווקות מאוחרת', url: '/services/late-singleness', path: path.join(__dirname, '../src/pages/Services/Singles/LateSinglenessPage.tsx') },
  { name: 'ליווי למציאת זוגיות', url: '/services/finding-relationship', path: path.join(__dirname, '../src/pages/Services/Singles/FindingRelationshipPage.tsx') },
  { name: 'ייעוץ זוגי באשדוד', url: '/couples-counseling-ashdod', path: path.join(__dirname, '../src/pages/Landing/CouplesCounselingAshdod/CouplesCounselingAshdodPage.tsx') },
  { name: 'הדרכת הורים באשדוד', url: '/parenting-guidance-ashdod', path: path.join(__dirname, '../src/pages/Landing/ParentingGuidanceAshdod/ParentingGuidanceAshdodPage.tsx') },
  { name: 'הדרכת הורים ל-ADHD באשדוד', url: '/parenting-adhd-ashdod', path: path.join(__dirname, '../src/pages/Landing/ParentingAdhdAshdod/ParentingAdhdAshdodPage.tsx') },
  { name: 'ייעוץ זוגי במשבר', url: '/services/couples/crisis', path: path.join(__dirname, '../src/pages/Landing/CouplesCrisis/CouplesCrisisPage.tsx') },
  { name: 'ייעוץ זוגי רגע לפני פרידה', url: '/services/couples/before-separation', path: path.join(__dirname, '../src/pages/Landing/CouplesBeforeSeparation/CouplesBeforeSeparationPage.tsx') }
];

services.forEach(service => {
  fullContent += `### [${service.name}](https://kesher.saharoni.com${service.url})\n\n`;
  if (fs.existsSync(service.path)) {
    const serviceContent = fs.readFileSync(service.path, 'utf8');

    // Extract text from <p>, <li>, <h1>, <h2>, <h3>
    const tagsRegex = /<(p|li|h1|h2|h3)(?:\s+[^>]*)?>(.*?)<\/\1>/gs;
    let match;
    while ((match = tagsRegex.exec(serviceContent)) !== null) {
      let text = match[2]
        .replace(/<[^>]+>/g, '') // remove inner tags like <br/>, <span>
        .trim();

      // Ignore short or irrelevant lines or React code
      if (text.length > 5 && !text.includes('className=') && !text.includes('{') && !text.includes('}')) {
        if (match[1] === 'h1' || match[1] === 'h2' || match[1] === 'h3') {
           fullContent += `\n#### ${text}\n`;
        } else if (match[1] === 'li') {
           fullContent += `- ${text}\n`;
        } else {
           fullContent += `${text}\n\n`;
        }
      }
    }
  }
  fullContent += '\n';
});

// 3. Add Blog Posts
fullContent += '## מאמרים מלאים (Blog Posts)\n\n';
const posts = loadPosts();

posts.filter(isPublishable).sort((a, b) => (b.date > a.date ? 1 : b.date < a.date ? -1 : 0)).forEach(post => {
  fullContent += `### [${post.title}](https://kesher.saharoni.com/blog/${post.id})\n`;
  fullContent += `תאריך: ${post.date} | קטגוריה: ${post.category}\n\n`;

  // Clean HTML from content for the llms text file
  const cleanContent = post.content
    .replace(/<h3[^>]*>/g, '\n#### ')
    .replace(/<\/h3>/g, '\n')
    .replace(/<p[^>]*>/g, '')
    .replace(/<\/p>/g, '\n\n')
    .replace(/<ul[^>]*>/g, '')
    .replace(/<\/ul>/g, '\n')
    .replace(/<li[^>]*>/g, '- ')
    .replace(/<\/li>/g, '\n')
    .replace(/<strong[^>]*>/g, '**')
    .replace(/<\/strong>/g, '**')
    .replace(/<em[^>]*>/g, '*')
    .replace(/<\/em>/g, '*')
    .replace(/<[^>]+>/g, '') // Remove remaining tags
    .trim();

  fullContent += cleanContent + '\n\n';
});

fs.writeFileSync(outputPath, fullContent, 'utf8');
console.log('Successfully generated public/llms-full.txt');
