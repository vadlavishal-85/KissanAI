import { useState } from 'react';
import {
  ArrowRight,
  CalendarDays,
  CheckCircle2,
  ClipboardCheck,
  Flower2,
  Info,
  Leaf,
  Sprout,
  Target,
} from 'lucide-react';
import stage1Img from '../assets/calendar-stage1.jpg';
import stage2Img from '../assets/calendar-stage2.jpg';
import stage3Img from '../assets/calendar-stage3.jpg';
import stage4Img from '../assets/calendar-stage4.jpg';
import stage5Img from '../assets/calendar-stage5.jpg';
import { useLanguage } from '../context/LanguageContext';
import type { LanguageCode } from '../types/api';
import '../styles/calendar.css';

interface StageContent {
  number: number;
  dayRange: string;
  title: string;
  imageAlt: string;
  activities: string[];
  outcome: string;
  guidanceNote: string;
}

interface CalendarCopy {
  heading: string;
  subtitle: string;
  keyActivitiesLabel: string;
  expectedOutcomeLabel: string;
  tapToExpand: string;
  selectedGuideLabel: string;
  accuracyNoteTitle: string;
  accuracyNote: string;
  stages: StageContent[];
}

const STAGE_IMAGES = [stage1Img, stage2Img, stage3Img, stage4Img, stage5Img];

function StageIcon({ num }: { num: number }) {
  if (num === 1) return <Leaf size={20} color="#2e7d32" aria-hidden="true" />;
  if (num === 2) return <Sprout size={20} color="#2e7d32" aria-hidden="true" />;
  if (num === 3) return <Leaf size={20} color="#15803d" aria-hidden="true" />;
  if (num === 4) return <Flower2 size={20} color="#eab308" aria-hidden="true" />;
  return (
    <span aria-hidden="true" style={{ fontSize: '1.15rem', lineHeight: 1 }}>
      🍅
    </span>
  );
}

const CALENDAR_COPY: Record<LanguageCode, CalendarCopy> = {
  en: {
    heading: 'Tomato Farming Calendar',
    subtitle: 'Complete 5-Stage Crop Guide from Nursery to Harvest',
    keyActivitiesLabel: 'Key Activities',
    expectedOutcomeLabel: 'Expected Outcome',
    tapToExpand: 'Select stage for quick focus',
    selectedGuideLabel: 'Selected Stage Focus',
    accuracyNoteTitle: 'General Reference Timeline',
    accuracyNote:
      'Day ranges shown here are a general reference only. Actual crop duration varies by variety, season, location, and cultivation method. No pesticide dosages, fertilizer quantities, or chemical schedules are prescribed — always follow soil-test results and verified local agricultural expert guidance.',
    stages: [
      {
        number: 1,
        dayRange: 'Days 1 – 25',
        title: 'Nursery / Seedling Care & Hygiene',
        imageAlt: 'Healthy tomato seedlings growing in nursery trays',
        activities: [
          'Raise healthy seedlings in a clean nursery bed or tray.',
          'Use disease-free, certified seeds.',
          'Maintain proper moisture and avoid waterlogging.',
          'Ensure adequate sunlight.',
          'Keep the nursery area clean and weed-free.',
        ],
        outcome: 'Strong, healthy seedlings ready for transplanting.',
        guidanceNote:
          'Clean nursery hygiene reduces early stress and supports uniform seedling establishment once moved to the main field.',
      },
      {
        number: 2,
        dayRange: 'Days 25 – 30',
        title: 'Transplanting & Establishment',
        imageAlt: 'Farmer carefully transplanting a young tomato seedling into prepared soil',
        activities: [
          'Transplant healthy seedlings at the appropriate stage.',
          'Maintain recommended plant spacing according to local agricultural guidance.',
          'Prepare the field with suitable organic matter.',
          'Provide appropriate irrigation after transplanting.',
          'Replace weak or damaged seedlings where necessary.',
        ],
        outcome: 'Well-established plants with good early growth.',
        guidanceNote:
          'Transplanting during cooler morning or evening hours helps reduce wilting shock and encourages healthy root settling.',
      },
      {
        number: 3,
        dayRange: 'Days 30 – 60',
        title: 'Vegetative Growth & Leaf Scouting',
        imageAlt: 'Healthy vegetative tomato plants with green leaves',
        activities: [
          'Maintain balanced nutrition according to soil-test and local recommendations.',
          'Provide appropriate irrigation.',
          'Regularly inspect leaves for early signs of pests and diseases.',
          'Watch for leaf spots, yellowing, curling, and pest damage.',
          'Keep the field clean and weed-free.',
        ],
        outcome: 'Healthy, vigorous plants with strong branches and leaf growth.',
        guidanceNote:
          'Early leaf scouting lets you photograph unusual spots quickly and consult verified guidance or your local agriculture officer before damage spreads.',
      },
      {
        number: 4,
        dayRange: 'Days 60 – 90',
        title: 'Flowering & Fruit Set Monitoring',
        imageAlt: 'Tomato plant showing yellow flowers and early fruit development',
        activities: [
          'Maintain adequate nutrition according to local recommendations.',
          'Maintain uniform soil moisture.',
          'Monitor flowering and fruit formation.',
          'Provide staking or plant support where appropriate.',
          'Monitor common sucking pests and take safe, verified action when needed.',
        ],
        outcome: 'Good flowering and fruit development.',
        guidanceNote:
          'Avoid sudden dry-wet soil swings during flowering so blossoms set fruits evenly and plants stay supported as fruit weight increases.',
      },
      {
        number: 5,
        dayRange: 'Days 90+',
        title: 'Harvesting & Grading',
        imageAlt: 'Cluster of ripe red tomatoes on the vine ready for harvest',
        activities: [
          'Harvest fruits at the appropriate maturity stage for the intended market.',
          'Harvest carefully at suitable intervals.',
          'Sort and grade fruits according to size and quality.',
          'Avoid unnecessary physical damage during harvesting.',
          'Store harvested tomatoes in a suitable cool, shaded place before marketing.',
        ],
        outcome: 'Good-quality, marketable tomatoes with reduced post-harvest losses.',
        guidanceNote:
          'Gentle handling and shaded storage preserve firmness, colour, and shelf life when transporting tomatoes to local mandis.',
      },
    ],
  },
  hi: {
    heading: 'टमाटर खेती कैलेंडर',
    subtitle: 'नर्सरी से कटाई तक 5-चरणीय संपूर्ण फसल मार्गदर्शिका',
    keyActivitiesLabel: 'प्रमुख गतिविधियाँ',
    expectedOutcomeLabel: 'अपेक्षित परिणाम',
    tapToExpand: 'विस्तार से देखने के लिए चरण चुनें',
    selectedGuideLabel: 'चयनित चरण विवरण',
    accuracyNoteTitle: 'सामान्य संदर्भ समय-सारणी',
    accuracyNote:
      'यहाँ दिखाए गए दिन केवल सामान्य संदर्भ के लिए हैं। फसल की वास्तविक अवधि किस्म, मौसम, स्थान और खेती की विधि के अनुसार बदलती है। इसमें कोई कीटनाशक मात्रा, उर्वरक खुराक या रासायनिक तालिका नहीं दी गई है — हमेशा मिट्टी जांच और स्थानीय कृषि विशेषज्ञ की सत्यापित सलाह मानें।',
    stages: [
      {
        number: 1,
        dayRange: 'दिन 1 – 25',
        title: 'नर्सरी / पौध देखभाल एवं स्वच्छता',
        imageAlt: 'नर्सरी ट्रे में उगते स्वस्थ टमाटर के पौधे',
        activities: [
          'स्वच्छ नर्सरी क्यारी या ट्रे में स्वस्थ पौध तैयार करें।',
          'रोग-मुक्त एवं प्रमाणित बीजों का उपयोग करें।',
          'उचित नमी बनाए रखें और जलभराव से बचें।',
          'पर्याप्त धूप सुनिश्चित करें।',
          'नर्सरी क्षेत्र को साफ़ और खरपतवार-मुक्त रखें।',
        ],
        outcome: 'रोपाई के लिए तैयार मजबूत और स्वस्थ पौध।',
        guidanceNote:
          'स्वच्छ नर्सरी प्रबंधन शुरुआती तनाव को कम करता है और मुख्य खेत में समान वृद्धि में मदद करता है।',
      },
      {
        number: 2,
        dayRange: 'दिन 25 – 30',
        title: 'रोपाई एवं पौध स्थापना',
        imageAlt: 'तैयार मिट्टी में टमाटर की पौध सावधानीपूर्वक रोपता किसान',
        activities: [
          'उचित अवस्था में स्वस्थ पौध की रोपाई करें।',
          'स्थानीय कृषि मार्गदर्शन के अनुसार पौधों के बीच अनुशंसित दूरी रखें।',
          'उपयुक्त जैविक खाद से खेत तैयार करें।',
          'रोपाई के बाद उचित सिंचाई करें।',
          'आवश्यकता होने पर कमजोर या क्षतिग्रस्त पौध बदल दें।',
        ],
        outcome: 'अच्छी शुरुआती वृद्धि के साथ सुस्थापित पौधे।',
        guidanceNote:
          'सुबह या शाम के ठंडे समय में रोपाई करने से मुरझाने का झटका कम होता है और जड़ें आसानी से जम जाती हैं।',
      },
      {
        number: 3,
        dayRange: 'दिन 30 – 60',
        title: 'वानस्पतिक वृद्धि एवं पत्ती निगरानी',
        imageAlt: 'हरी पत्तियों वाले स्वस्थ और बढ़ते टमाटर के पौधे',
        activities: [
          'मिट्टी जांच और स्थानीय अनुशंसा के अनुसार संतुलित पोषण बनाए रखें।',
          'उचित अंतराल पर सिंचाई करें।',
          'कीटों और रोगों के शुरुआती संकेतों के लिए पत्तियों की नियमित जांच करें।',
          'पत्ती के धब्बे, पीलापन, मुड़ना और कीट क्षति पर ध्यान दें।',
          'खेत को साफ़ और खरपतवार-मुक्त रखें।',
        ],
        outcome: 'मजबूत शाखाओं और अच्छी पत्ती वृद्धि वाले स्वस्थ पौधे।',
        guidanceNote:
          'नियमित निगरानी से असामान्य लक्षणों की फोटो लेकर समय रहते सत्यापित सलाह या कृषि अधिकारी की मदद ली जा सकती है।',
      },
      {
        number: 4,
        dayRange: 'दिन 60 – 90',
        title: 'फूल आना एवं फल लगने की निगरानी',
        imageAlt: 'पीले फूलों और छोटे फलों से युक्त टमाटर का पौधा',
        activities: [
          'स्थानीय अनुशंसा के अनुसार पर्याप्त पोषण बनाए रखें।',
          'मिट्टी में समान नमी बनाए रखें।',
          'फूल आने और फल बनने की निगरानी करें।',
          'जहाँ आवश्यक हो वहाँ सहारा (स्टेकिंग) दें।',
          'चूसक कीटों पर नज़र रखें और आवश्यकतानुसार सुरक्षित, सत्यापित उपाय करें।',
        ],
        outcome: 'अच्छे फूल और बेहतर फल विकास।',
        guidanceNote:
          'फूल आने के दौरान अधिक सूखे या अत्यधिक गीलेपन से बचें और फलों के वजन के अनुसार पौधों को सहारा दें।',
      },
      {
        number: 5,
        dayRange: 'दिन 90+',
        title: 'कटाई एवं ग्रेडिंग',
        imageAlt: 'पौधे पर लगे पके लाल टमाटर कटाई के लिए तैयार',
        activities: [
          'बाजार के अनुसार उपयुक्त परिपक्वता अवस्था में फलों की तुड़ाई करें।',
          'उपयुक्त अंतराल पर सावधानीपूर्वक कटाई करें।',
          'आकार और गुणवत्ता के अनुसार फलों की छंटाई और ग्रेडिंग करें।',
          'तुड़ाई के दौरान अनावश्यक शारीरिक नुकसान से बचें।',
          'बिक्री से पहले टमाटर को ठंडे और छायादार स्थान पर रखें।',
        ],
        outcome: 'कम नुकसान के साथ अच्छी गुणवत्ता वाले बिक्री योग्य टमाटर।',
        guidanceNote:
          'सावधानीपूर्वक तुड़ाई और छायादार भंडारण से मंडी ले जाते समय टमाटर की ताज़गी और गुणवत्ता बनी रहती है।',
      },
    ],
  },
  te: {
    heading: 'టమాటా సాగు క్యాలెండర్',
    subtitle: 'నారుమడి నుండి కోత వరకు పూర్తి 5-దశల పంట మార్గదర్శిని',
    keyActivitiesLabel: 'ప్రధాన పనులు',
    expectedOutcomeLabel: 'ఆశించిన ఫలితం',
    tapToExpand: 'వివరాలు చూడటానికి దశను ఎంచుకోండి',
    selectedGuideLabel: 'ఎంచుకున్న దశ వివరణ',
    accuracyNoteTitle: 'సాధారణ సూచన కాలక్రమం',
    accuracyNote:
      'ఇక్కడ చూపిన రోజుల పరిధి సాధారణ సూచన మాత్రమే. రకం, సీజన్, ప్రాంతం మరియు సాగు విధానాన్ని బట్టి పంట కాలం మారుతుంది. ఇందులో ఎటువంటి పురుగుమందు మోతాదులు, ఎరువుల పరిమాణాలు లేదా రసాయన పట్టికలు లేవు — ఎల్లప్పుడూ మట్టి పరీక్ష మరియు స్థానిక వ్యవసాయ నిపుణుల ధృవీకరించిన సూచనలను పాటించండి.',
    stages: [
      {
        number: 1,
        dayRange: 'రోజులు 1 – 25',
        title: 'నారుమడి / నారు సంరక్షణ & శుభ్రత',
        imageAlt: 'నారుమడి ట్రేలలో పెరుగుతున్న ఆరోగ్యకరమైన టమాటా నారు',
        activities: [
          'శుభ్రమైన నారుమడి లేదా ట్రేలలో ఆరోగ్యకరమైన నారు పెంచండి.',
          'వ్యాధి రహిత, ధృవీకరించిన విత్తనాలను వాడండి.',
          'సరైన తేమను కాపాడుతూ నీరు నిల్వ ఉండకుండా చూడండి.',
          'తగినంత సూర్యరశ్మి అందేలా చూడండి.',
          'నారుమడి పరిసరాలను శుభ్రంగా, కలుపు లేకుండా ఉంచండి.',
        ],
        outcome: 'నాటడానికి సిద్ధంగా ఉన్న బలమైన, ఆరోగ్యకరమైన నారు.',
        guidanceNote:
          'నారుమడి శుభ్రత ప్రారంభ ఒత్తిడిని తగ్గించి ప్రధాన పొలంలో సమాన ఎదుగుదలకు సహాయపడుతుంది.',
      },
      {
        number: 2,
        dayRange: 'రోజులు 25 – 30',
        title: 'నారు నాటడం & స్థాపన',
        imageAlt: 'సిద్ధం చేసిన నేలలో టమాటా నారును జాగ్రత్తగా నాటుతున్న రైతు',
        activities: [
          'సరైన దశలో ఆరోగ్యకరమైన నారును నాటండి.',
          'స్థానిక వ్యవసాయ మార్గదర్శకాల ప్రకారం మొక్కల మధ్య దూరం పాటించండి.',
          'తగిన సేంద్రియ ఎరువులతో పొలాన్ని సిద్ధం చేయండి.',
          'నాటిన తర్వాత తగిన నీటిపారుదల అందించండి.',
          'అవసరమైతే బలహీనమైన లేదా దెబ్బతిన్న మొక్కల స్థానంలో కొత్తవి నాటండి.',
        ],
        outcome: 'మంచి ప్రారంభ ఎదుగుదలతో బాగా స్థిరపడిన మొక్కలు.',
        guidanceNote:
          'ఉదయం లేదా సాయంత్రం చల్లటి వేళల్లో నారు నాటితే వాడిపోయే ఒత్తిడి తగ్గి వేర్లు త్వరగా పట్టుకుంటాయి.',
      },
      {
        number: 3,
        dayRange: 'రోజులు 30 – 60',
        title: 'మొక్క ఎదుగుదల & ఆకు పరిశీలన',
        imageAlt: 'ఆరోగ్యకరమైన ఆకులతో ఎదుగుతున్న టమాటా మొక్కలు',
        activities: [
          'మట్టి పరీక్ష మరియు స్థానిక సూచనల ప్రకారం సమతుల పోషణ అందించండి.',
          'సరైన నీటిపారుదల అందించండి.',
          'చీడపీడలు మరియు వ్యాధుల ప్రారంభ లక్షణాల కోసం ఆకులను తరచుగా పరిశీలించండి.',
          'ఆకు మచ్చలు, పసుపు రంగు, ముడుచుకోవడం మరియు పురుగు నష్టం గమనించండి.',
          'పొలాన్ని శుభ్రంగా, కలుపు లేకుండా ఉంచండి.',
        ],
        outcome: 'బలమైన కొమ్మలు మరియు ఆకు ఎదుగుదలతో ఆరోగ్యకరమైన మొక్కలు.',
        guidanceNote:
          'తొలి దశలోనే ఆకులను పరిశీలిస్తే వ్యాప్తికి ముందే ఫోటో తీసి ధృవీకరించిన సలహా లేదా వ్యవసాయ అధికారిని సంప్రదించవచ్చు.',
      },
      {
        number: 4,
        dayRange: 'రోజులు 60 – 90',
        title: 'పూత & కాయ ఏర్పడటంపై పర్యవేక్షణ',
        imageAlt: 'పసుపు పూలు మరియు చిన్న కాయలతో టమాటా మొక్క',
        activities: [
          'స్థానిక సూచనల ప్రకారం తగిన పోషణను కొనసాగించండి.',
          'నేలలో సమాన తేమను నిర్వహించండి.',
          'పూత మరియు కాయ ఏర్పడటాన్ని గమనించండి.',
          'అవసరమైన చోట మొక్కలకు కర్రలు/ఆధారం ఇవ్వండి.',
          'రసం పీల్చే పురుగులను గమనిస్తూ అవసరమైనప్పుడు సురక్షిత, ధృవీకరించిన చర్యలు తీసుకోండి.',
        ],
        outcome: 'మంచి పూత మరియు కాయ అభివృద్ధి.',
        guidanceNote:
          'పూత దశలో నేల బాగా ఆరిపోకుండా లేదా నీరు నిల్వ ఉండకుండా చూసుకుని, కాయ బరువుకు అనుగుణంగా ఆధారం కల్పించండి.',
      },
      {
        number: 5,
        dayRange: 'రోజులు 90+',
        title: 'కోత & గ్రేడింగ్',
        imageAlt: 'కోతకు సిద్ధంగా ఉన్న పండిన ఎర్ర టమాటాలు',
        activities: [
          'మార్కెట్ అవసరానికి తగిన పరిపక్వత దశలో కాయలను కోయండి.',
          'సరైన విరామాలలో జాగ్రత్తగా కోత చేపట్టండి.',
          'పరిమాణం మరియు నాణ్యత ప్రకారం కాయలను వేరు చేసి గ్రేడ్ చేయండి.',
          'కోత సమయంలో కాయలకు భౌతిక నష్టం కలగకుండా చూడండి.',
          'మార్కెటింగ్‌కు ముందు చల్లని, నీడ గల ప్రదేశంలో నిల్వ చేయండి.',
        ],
        outcome: 'తక్కువ నష్టంతో మంచి నాణ్యమైన, మార్కెట్‌కు అనుకూలమైన టమాటాలు.',
        guidanceNote:
          'మృదువుగా నిర్వహించడం మరియు నీడలో నిల్వ చేయడం ద్వారా మండికి తరలించేటప్పుడు టమాటాల తాజాదనం నిలుస్తుంది.',
      },
    ],
  },
};

export function FarmingCalendarPage() {
  const { language } = useLanguage();
  const copy = CALENDAR_COPY[language];
  const [expandedStage, setExpandedStage] = useState<number | null>(null);

  const selected =
    expandedStage !== null ? copy.stages.find((s) => s.number === expandedStage) ?? null : null;

  return (
    <section className="cal-page" aria-label={copy.heading}>
      <header className="cal-header">
        <div className="cal-heading-row">
          <CalendarDays size={32} color="#1b5e20" aria-hidden="true" />
          <h1 className="cal-title">{copy.heading}</h1>
          <span aria-hidden="true" style={{ fontSize: '1.85rem', lineHeight: 1 }}>
            🍅
          </span>
        </div>
        <p className="cal-subtitle">{copy.subtitle}</p>
      </header>

      <div className="cal-grid">
        {copy.stages.map((stage, idx) => {
          const isExpanded = expandedStage === stage.number;
          return (
            <div key={stage.number} className="cal-stage-wrap">
              <article
                className={`cal-card ${isExpanded ? 'expanded' : ''}`}
                role="button"
                tabIndex={0}
                aria-expanded={isExpanded}
                onClick={() =>
                  setExpandedStage((prev) => (prev === stage.number ? null : stage.number))
                }
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    setExpandedStage((prev) => (prev === stage.number ? null : stage.number));
                  }
                }}
              >
                <div className="cal-day-pill">
                  <span className="cal-stage-num">{stage.number}</span>
                  <span>{stage.dayRange}</span>
                </div>

                <div className="cal-stage-title-row">
                  <StageIcon num={stage.number} />
                  <h2 className="cal-stage-title">{stage.title}</h2>
                </div>

                <div className="cal-photo-wrap">
                  <img
                    src={STAGE_IMAGES[idx]}
                    alt={stage.imageAlt}
                    className="cal-photo"
                    loading="lazy"
                  />
                </div>

                <div className="cal-section-bar">
                  <ClipboardCheck size={14} aria-hidden="true" />
                  <span>{copy.keyActivitiesLabel}</span>
                </div>

                <ul className="cal-checklist">
                  {stage.activities.map((item, i) => (
                    <li key={i}>
                      <CheckCircle2 size={14} className="cal-check-icon" aria-hidden="true" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>

                <div className="cal-outcome-box">
                  <div className="cal-outcome-head">
                    <Target size={14} aria-hidden="true" />
                    <span>{copy.expectedOutcomeLabel}</span>
                  </div>
                  <p className="cal-outcome-text">{stage.outcome}</p>
                </div>

                <div className="cal-expand-hint">{copy.tapToExpand}</div>
              </article>

              {idx < copy.stages.length - 1 && (
                <span className="cal-arrow-connector" aria-hidden="true">
                  <ArrowRight size={14} strokeWidth={2.8} />
                </span>
              )}
            </div>
          );
        })}
      </div>

      {selected && (
        <div className="cal-detail-banner" role="region" aria-label={selected.title}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.35rem' }}>
            <StageIcon num={selected.number} />
            <strong style={{ color: '#144d1e', fontSize: '0.98rem' }}>
              {copy.selectedGuideLabel}: {selected.number}. {selected.title} ({selected.dayRange})
            </strong>
          </div>
          <p style={{ margin: 0, fontSize: '0.9rem', color: '#244a2a', lineHeight: 1.55 }}>
            {selected.guidanceNote}
          </p>
        </div>
      )}

      <aside className="cal-note-panel" role="note">
        <Info size={18} style={{ flexShrink: 0, marginTop: 2, color: '#1b5e20' }} aria-hidden="true" />
        <div>
          <strong>{copy.accuracyNoteTitle}:</strong> {copy.accuracyNote}
        </div>
      </aside>
    </section>
  );
}
