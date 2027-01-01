import React, { useState } from 'react'
import { BrowserRouter as Router, Navigate, Routes, Route } from 'react-router-dom'
import Layout from './components/Layout/Layout'
import ScrollToTop from './components/ScrollToTop'
import { hasPrintables } from './features/printables/registry'

type PageModule = { default: React.ComponentType };
const loadable = (loader: () => Promise<PageModule>) => {
  let Component: React.ComponentType | undefined;
  let pending: Promise<void> | undefined;
  const preload = () => { pending ??= loader().then((module) => { Component = module.default; }); return pending; };
  const LoadablePage = () => {
    const [, refresh] = useState(0);
    React.useEffect(() => { if (Component) return; let active = true; preload().then(() => { if (active) refresh((value) => value + 1); }); return () => { active = false; }; }, []);
    if (!Component) return <div className="route-loading" role="status">טוענת...</div>;
    return <Component />;
  };
  return { Page: LoadablePage, preload };
};

const servicesHub = loadable(() => import('./pages/Services/ServicesHub'));
const home = loadable(() => import('./pages/Home/Home'));
const couples = loadable(() => import('./pages/Services/Couples/CouplesCounseling'));
const premarital = loadable(() => import('./pages/Services/Premarital/PremaritalFirstYearPage'));
const parenting = loadable(() => import('./pages/Services/Parenting/ParentingGuidance'));
const regionalParenting = loadable(() => import('./pages/Services/Parenting/GanYavneParentingPage'));
const sensitiveParenting = loadable(() => import('./pages/Services/Parenting/SensitiveChildParentingPage'));
const mediation = loadable(() => import('./pages/Services/Mediation/MediationPage'));
const parentingCoordination = loadable(() => import('./pages/Services/ParentingCoordination/ParentingCoordinationPage'));
const parentingCoordinationCategory = loadable(() => import('./pages/Blog/ParentingCoordinationCategory'));
const gifted = loadable(() => import('./pages/Services/Gifted/GiftedParentingPage'));
const aliyah = loadable(() => import('./pages/Services/Aliyah/AliyahFamiliesPage'));
const relocation = loadable(() => import('./pages/Services/Relocation/CouplesAliyahRelocationPage'));
const lateSingleness = loadable(() => import('./pages/Services/Singles/LateSinglenessPage'));
const findingRelationship = loadable(() => import('./pages/Services/Singles/FindingRelationshipPage'));
const financialGuidance = loadable(() => import('./pages/Services/FinancialGuidance/FinancialGuidancePage'));
const familyFinances = loadable(() => import('./pages/Blog/FamilyFinancesCategory'));
const financialCouplesLanding = loadable(() => import('./pages/Landing/Financial/FinancialCouplesPage'));
const financialBudgetLanding = loadable(() => import('./pages/Landing/Financial/FinancialBudgetPage'));
const blogList = loadable(() => import('./pages/Blog/BlogList'));
const blogPost = loadable(() => import('./pages/Blog/BlogPost'));
const faq = loadable(() => import('./pages/FAQ/FAQ'));
const faqDetail = loadable(() => import('./pages/FAQ/FaqDetail'));
const about = loadable(() => import('./pages/About/AboutPage'));
const contact = loadable(() => import('./pages/Contact/ContactPage'));
const appointment = loadable(() => import('./pages/Appointment/AppointmentPage'));
const accessibility = loadable(() => import('./pages/Legal/AccessibilityPage'));
const privacy = loadable(() => import('./pages/Legal/PrivacyPolicy'));
const terms = loadable(() => import('./pages/Legal/TermsOfUse'));
const now = loadable(() => import('./pages/Now/NowPage'));
const friends = loadable(() => import('./pages/Friends/FriendsPage'));
const links = loadable(() => import('./pages/Links/LinksPage'));
const lectures = loadable(() => import('./pages/Lectures/LecturesPage'));
const couplesCounselingAshdod = loadable(() => import('./pages/Landing/CouplesCounselingAshdod/CouplesCounselingAshdodPage'));
const parentingGuidanceAshdod = loadable(() => import('./pages/Landing/ParentingGuidanceAshdod/ParentingGuidanceAshdodPage'));
const couplesMediationAshdod = loadable(() => import('./pages/Landing/CouplesMediationAshdod/CouplesMediationAshdodPage'));
const couplesCrisisAshdod = loadable(() => import('./pages/Landing/CouplesCrisisAshdod/CouplesCrisisAshdodPage'));
const parentingAdhdAshdod = loadable(() => import('./pages/Landing/ParentingAdhdAshdod/ParentingAdhdAshdodPage'));
const couplesCounselingGanYavne = loadable(() => import('./pages/Landing/CouplesCounselingGanYavne/CouplesCounselingGanYavnePage'));
const couplesCrisis = loadable(() => import('./pages/Landing/CouplesCrisis/CouplesCrisisPage'));
const couplesBeforeSeparation = loadable(() => import('./pages/Landing/CouplesBeforeSeparation/CouplesBeforeSeparationPage'));
const couplesAfterInfidelity = loadable(() => import('./pages/Landing/Compact/CouplesAfterInfidelityPage'));
const parentingDivorce = loadable(() => import('./pages/Landing/Compact/ParentingDivorcePage'));
const parentingEarlyChildhood = loadable(() => import('./pages/Landing/Compact/ParentingEarlyChildhoodPage'));
const couplesAdhd = loadable(() => import('./pages/Landing/Compact/CouplesAdhdPage'));
const couplesSecondChapter = loadable(() => import('./pages/Landing/Compact/CouplesSecondChapterPage'));
const thankYouBooked = loadable(() => import('./pages/ThankYou/ThankYouBookedPage'));
const thankYouContact = loadable(() => import('./pages/ThankYou/ThankYouContactPage'));
const labHub = loadable(() => import('./pages/Tools/ToolsHub'));
const labConflict = loadable(() => import('./pages/Tools/ConflictPage'));
const labRegulation = loadable(() => import('./pages/Tools/RegulationPage'));
const labFamily = loadable(() => import('./pages/Tools/FamilyPage'));
const labBalance = loadable(() => import('./pages/Tools/BalancePage'));
const labJourney = loadable(() => import('./pages/Tools/JourneyPage'));
const printables = loadable(() => import('./pages/Tools/PrintablesPage'));
const notFound = loadable(() => import('./pages/NotFound/NotFound'));

const { Page: ParentingCoordinationPage } = parentingCoordination;
const { Page: ParentingCoordinationCategory } = parentingCoordinationCategory;
const { Page: Home } = home;
const { Page: CouplesCounseling } = couples; const { Page: PremaritalPage } = premarital; const { Page: ParentingGuidance } = parenting; const { Page: MediationPage } = mediation; const { Page: GiftedParentingPage } = gifted; const { Page: AliyahFamiliesPage } = aliyah; const { Page: RelocationPage } = relocation; const { Page: LateSinglenessPage } = lateSingleness; const { Page: FindingRelationshipPage } = findingRelationship;
const { Page: FinancialGuidancePage } = financialGuidance;
const { Page: FamilyFinancesCategory } = familyFinances;
const { Page: BlogList } = blogList; const { Page: BlogPost } = blogPost; const { Page: FAQ } = faq; const { Page: FaqDetailPage } = faqDetail; const { Page: AboutPage } = about; const { Page: ContactPage } = contact; const { Page: AppointmentPage } = appointment; const { Page: AccessibilityPage } = accessibility; const { Page: PrivacyPolicy } = privacy; const { Page: TermsOfUse } = terms; const { Page: NowPage } = now; const { Page: FriendsPage } = friends; const { Page: LinksPage } = links; const { Page: LecturesPage } = lectures;
const { Page: CouplesCounselingAshdodPage } = couplesCounselingAshdod; const { Page: ParentingGuidanceAshdodPage } = parentingGuidanceAshdod; const { Page: CouplesMediationAshdodPage } = couplesMediationAshdod; const { Page: CouplesCrisisAshdodPage } = couplesCrisisAshdod; const { Page: ParentingAdhdAshdodPage } = parentingAdhdAshdod; const { Page: CouplesCounselingGanYavnePage } = couplesCounselingGanYavne; const { Page: CouplesCrisisPage } = couplesCrisis; const { Page: CouplesBeforeSeparationPage } = couplesBeforeSeparation;
const { Page: CouplesAfterInfidelityPage } = couplesAfterInfidelity; const { Page: ParentingDivorcePage } = parentingDivorce; const { Page: ParentingEarlyChildhoodPage } = parentingEarlyChildhood; const { Page: CouplesAdhdPage } = couplesAdhd; const { Page: CouplesSecondChapterPage } = couplesSecondChapter;
const { Page: ThankYouBookedPage } = thankYouBooked; const { Page: ThankYouContactPage } = thankYouContact; const { Page: NotFound } = notFound;

const { Page: FinancialCouplesLandingPage } = financialCouplesLanding;
const { Page: FinancialBudgetLandingPage } = financialBudgetLanding;
const routeLoaders: Array<[RegExp, () => Promise<void>]> = [
  [/^\/services\/?$/, servicesHub.preload],
  [/^\/parenting-guidance-gan-yavne-shfela\/?$/, regionalParenting.preload],
  [/^\/highly-sensitive-child-parenting\/?$/, sensitiveParenting.preload],
  ...(hasPrintables ? [[/^\/tools\/printables(?:\/[^/]+)?\/?$/, printables.preload] as [RegExp, () => Promise<void>]] : []),
  [/^\/tools\/?$/, labHub.preload], [/^\/tools\/conflict-cycle\/?$/, labConflict.preload], [/^\/tools\/emotional-regulation\/?$/, labRegulation.preload], [/^\/tools\/family-connections\/?$/, labFamily.preload], [/^\/tools\/couple-balance\/?$/, labBalance.preload], [/^\/tools\/change-journey\/?$/, labJourney.preload],
  [/^\/$/, home.preload], [/^\/services\/family-financial-guidance\/?$/, financialGuidance.preload], [/^\/blog\/category\/family-finances\/?$/, familyFinances.preload], [/^\/financial-guidance-couples\/?$/, financialCouplesLanding.preload], [/^\/family-budget-guidance\/?$/, financialBudgetLanding.preload], [/^\/couples-counseling-ashdod\/?$/, couplesCounselingAshdod.preload], [/^\/parenting-guidance-ashdod\/?$/, parentingGuidanceAshdod.preload], [/^\/couples-mediation-ashdod\/?$/, couplesMediationAshdod.preload], [/^\/couples-crisis-ashdod\/?$/, couplesCrisisAshdod.preload], [/^\/parenting-adhd-ashdod\/?$/, parentingAdhdAshdod.preload], [/^\/couples-counseling-gan-yavne\/?$/, couplesCounselingGanYavne.preload],
  [/^\/couples-counseling-after-infidelity\/?$/, couplesAfterInfidelity.preload], [/^\/parenting-guidance-divorce\/?$/, parentingDivorce.preload], [/^\/parenting-guidance-early-childhood\/?$/, parentingEarlyChildhood.preload], [/^\/couples-adhd\/?$/, couplesAdhd.preload], [/^\/couples-second-chapter\/?$/, couplesSecondChapter.preload],
  [/^\/services\/couples\/ashdod\/?$/, couplesCounselingAshdod.preload], [/^\/services\/couples\/crisis\/?$/, couplesCrisis.preload], [/^\/services\/couples\/before-separation\/?$/, couplesBeforeSeparation.preload], [/^\/thank-you-booked\/?$/, thankYouBooked.preload], [/^\/thank-you-contact\/?$/, thankYouContact.preload], [/^\/about\/?$/, about.preload], [/^\/now\/?$/, now.preload], [/^\/friends\/?$/, friends.preload], [/^\/links\/?$/, links.preload], [/^\/lectures\/?$/, lectures.preload], [/^\/services\/couples\/?$/, couples.preload], [/^\/services\/premarital-first-year\/?$/, premarital.preload], [/^\/services\/parenting\/?$/, parenting.preload], [/^\/services\/mediation\/?$/, mediation.preload], [/^\/services\/parenting-coordination\/?$/, parentingCoordination.preload], [/^\/services\/gifted-parenting\/?$/, gifted.preload], [/^\/services\/aliyah-families\/?$/, aliyah.preload], [/^\/services\/couples-aliyah-relocation\/?$/, relocation.preload], [/^\/services\/late-singleness\/?$/, lateSingleness.preload], [/^\/services\/finding-relationship\/?$/, findingRelationship.preload], [/^\/blog\/category\/parenting-coordination\/?$/, parentingCoordinationCategory.preload], [/^\/blog\/?$/, blogList.preload], [/^\/blog\/[^/]+\/?$/, blogPost.preload], [/^\/faq\/?$/, faq.preload], [/^\/faq\/[^/]+\/?$/, faqDetail.preload], [/^\/contact\/parenting-coordination\/?$/, contact.preload], [/^\/contact\/?$/, contact.preload], [/^\/appointment\/?$/, appointment.preload], [/^\/accessibility\/?$/, accessibility.preload], [/^\/privacy\/?$/, privacy.preload], [/^\/terms\/?$/, terms.preload],
];

// eslint-disable-next-line react-refresh/only-export-components
export const preloadRoute = (pathname: string) => (routeLoaders.find(([pattern]) => pattern.test(pathname))?.[1] ?? notFound.preload)();

function App() {
  return <Router><ScrollToTop /><Layout><Routes>
    <Route path="/" element={<Home />} />
    <Route path="/services" element={<servicesHub.Page />} />
    <Route path="/parenting-guidance-gan-yavne-shfela" element={<regionalParenting.Page />} />
    <Route path="/highly-sensitive-child-parenting" element={<sensitiveParenting.Page />} />
    <Route path="/tools" element={<labHub.Page />} />
    {hasPrintables && <Route path="/tools/printables" element={<printables.Page />} />}
    {hasPrintables && <Route path="/tools/printables/:slug" element={<printables.Page />} />}
    <Route path="/tools/conflict-cycle" element={<labConflict.Page />} />
    <Route path="/tools/emotional-regulation" element={<labRegulation.Page />} />
    <Route path="/tools/family-connections" element={<labFamily.Page />} />
    <Route path="/tools/couple-balance" element={<labBalance.Page />} />
    <Route path="/tools/change-journey" element={<labJourney.Page />} />
    <Route path="/services/family-financial-guidance" element={<FinancialGuidancePage />} />
    <Route path="/blog/category/family-finances" element={<FamilyFinancesCategory />} />
    <Route path="/financial-guidance-couples" element={<FinancialCouplesLandingPage />} />
    <Route path="/family-budget-guidance" element={<FinancialBudgetLandingPage />} />
    <Route path="/couples-counseling-ashdod" element={<CouplesCounselingAshdodPage />} /><Route path="/parenting-guidance-ashdod" element={<ParentingGuidanceAshdodPage />} /><Route path="/couples-mediation-ashdod" element={<CouplesMediationAshdodPage />} /><Route path="/couples-crisis-ashdod" element={<CouplesCrisisAshdodPage />} /><Route path="/parenting-adhd-ashdod" element={<ParentingAdhdAshdodPage />} /><Route path="/couples-counseling-gan-yavne" element={<CouplesCounselingGanYavnePage />} />
    <Route path="/couples-counseling-after-infidelity" element={<CouplesAfterInfidelityPage />} /><Route path="/parenting-guidance-divorce" element={<ParentingDivorcePage />} /><Route path="/parenting-guidance-early-childhood" element={<ParentingEarlyChildhoodPage />} /><Route path="/couples-adhd" element={<CouplesAdhdPage />} /><Route path="/couples-second-chapter" element={<CouplesSecondChapterPage />} />
    <Route path="/services/couples/ashdod" element={<Navigate to="/couples-counseling-ashdod" replace />} /><Route path="/services/couples/crisis" element={<CouplesCrisisPage />} /><Route path="/services/couples/before-separation" element={<CouplesBeforeSeparationPage />} />
    <Route path="/thank-you-booked" element={<ThankYouBookedPage />} /><Route path="/thank-you-contact" element={<ThankYouContactPage />} /><Route path="/about" element={<AboutPage />} /><Route path="/now" element={<NowPage />} /><Route path="/friends" element={<FriendsPage />} /><Route path="/links" element={<LinksPage />} /><Route path="/lectures" element={<LecturesPage />} />
    <Route path="/services/couples" element={<CouplesCounseling />} /><Route path="/services/premarital-first-year" element={<PremaritalPage />} /><Route path="/services/parenting" element={<ParentingGuidance />} /><Route path="/services/mediation" element={<MediationPage />} /><Route path="/services/parenting-coordination" element={<ParentingCoordinationPage />} /><Route path="/services/gifted-parenting" element={<GiftedParentingPage />} /><Route path="/services/aliyah-families" element={<AliyahFamiliesPage />} /><Route path="/services/couples-aliyah-relocation" element={<RelocationPage />} /><Route path="/services/late-singleness" element={<LateSinglenessPage />} /><Route path="/services/finding-relationship" element={<FindingRelationshipPage />} /><Route path="/services/singles-guidance" element={<Navigate to="/services/late-singleness" replace />} />
    <Route path="/blog" element={<BlogList />} /><Route path="/blog/category/parenting-coordination" element={<ParentingCoordinationCategory />} /><Route path="/blog/:id" element={<BlogPost />} /><Route path="/faq" element={<FAQ />} /><Route path="/faq/:slug" element={<FaqDetailPage />} /><Route path="/contact/parenting-coordination" element={<ContactPage />} /><Route path="/contact" element={<ContactPage />} /><Route path="/appointment" element={<AppointmentPage />} /><Route path="/accessibility" element={<AccessibilityPage />} /><Route path="/privacy" element={<PrivacyPolicy />} /><Route path="/terms" element={<TermsOfUse />} /><Route path="*" element={<NotFound />} />
  </Routes></Layout></Router>
}
export default App
