import type { LanguageCode } from '../types/api';

export interface TranslationStrings {
  brandSubtitle: string;
  navHome: string;
  navDetect: string;
  navResults: string;
  navAsk: string;
  navSchemes: string;
  navMarketPrices: string;
  navHowItWorks: string;
  navAbout: string;
  navLogin: string;
  navLogout: string;
  secIdentification: string;
  secSymptoms: string;
  secCauses: string;
  secSpread: string;
  secConditions: string;
  secPrecautions: string;
  secManagement: string;
  secEvidence: string;
  secSafety: string;
  healthyHeadline: string;
  healthyNote: string;
  unsupportedDiseaseNote: string;
  technicalDetailsToggle: string;
  originalEnglishExcerptLabel: string;
  citationVerifiedLabel: string;
  evidenceFallbackBadge: string;
  aiSummaryBadge: string;
  languageLabel: string;
  heroTitle: string;
  heroDescription: string;
  heroFeature1: string;
  heroFeature2: string;
  heroFeature3: string;
  uploadCardTitle: string;
  uploadFormatsHint: string;
  uploadDropPrompt: string;
  uploadBrowseBtn: string;
  uploadRemoveBtn: string;
  uploadChangeBtn: string;
  uploadDetectBtn: string;
  uploadAnalyzingBtn: string;
  uploadInvalidType: string;
  uploadTooLarge: string;
  feature1Title: string;
  feature1Desc: string;
  feature2Title: string;
  feature2Desc: string;
  feature3Title: string;
  feature3Desc: string;
  feature4Title: string;
  feature4Desc: string;
  importantNoticePrefix: string;
  importantNoticeText: string;
  howTitle: string;
  howSubtitle: string;
  howStep1Title: string;
  howStep1Desc: string;
  howStep2Title: string;
  howStep2Desc: string;
  howStep3Title: string;
  howStep3Desc: string;
  aboutTitle: string;
  aboutDesc: string;
  aboutSupportedTitle: string;
  aboutUnsupportedTitle: string;
  detectPageTitle: string;
  detectPageSubtitle: string;
  detectQuestionLabel: string;
  detectQuestionPlaceholder: string;
  detectAnalyzeBtn: string;
  detectPredictBtn: string;
  detectFullAnalyzeBtn: string;
  detectViewResultsBtn: string;
  detectEmptyTitle: string;
  detectEmptyDesc: string;
  resultsPageTitle: string;
  resultsPageSubtitle: string;
  resultsEmptyTitle: string;
  resultsEmptyDesc: string;
  resultsAnalysisStatusLabel: string;
  topPredictionsHeading: string;
  safetyValidationHeading: string;
  svEntryGuardLabel: string;
  svLlmCalledLabel: string;
  svProviderLabel: string;
  svCitationsVerifiedLabel: string;
  svReasonLabel: string;
  svIndicatorsLabel: string;
  svDroppedCitationsLabel: string;
  svYes: string;
  svNo: string;
  systemStatusTitle: string;
  backendChecking: string;
  backendOnline: string;
  backendOffline: string;
  authPendingNote: string;
  resultHeading: string;
  predictedDiseaseLabel: string;
  predictionStatusLabel: string;
  modelScoreLabel: string;
  uncertaintyStatusLabel: string;
  predictionMarginLabel: string;
  entropyLabel: string;
  uncalibratedNote: string;
  limitationsHeading: string;
  limitationsText: string;
  advisoryHeading: string;
  advisoryMeaningLabel: string;
  advisoryActionsLabel: string;
  advisoryPrecautionsLabel: string;
  advisoryExpertLabel: string;
  advisoryUnsupportedTopicsLabel: string;
  advisoryDisabledNotice: string;
  advisoryReturnedLangPrefix: string;
  advisoryEnglishFallbackNote: string;
  evidenceHeading: string;
  evidenceEmpty: string;
  evidenceSourceLabel: string;
  evidenceCitationLabel: string;
  evidenceOpenSource: string;
  safetyHeading: string;
  safetyText: string;
  statusAccepted: string;
  statusUncertain: string;
  statusAbstained: string;
  statusUnsupportedClass: string;
  statusOutOfDomain: string;
  statusAmbiguous: string;
  statusInsufficient: string;
  statusEmptyIndex: string;
  statusLlmDisabled: string;
  statusProviderUnavailable: string;
  statusBlockedUnsafe: string;
  askPageTitle: string;
  askPageSubtitle: string;
  askInputLabel: string;
  askInputPlaceholder: string;
  askSendBtn: string;
  askSendingBtn: string;
  askEmptyTitle: string;
  askEmptyDesc: string;
  askUserQuestionLabel: string;
  askResponseLabel: string;
  askNoAdviceFallback: string;
  askScopeNote: string;
  errorGenericTitle: string;
  errorTimeout: string;
  errorNetwork: string;
  footerCredit: string;
}

export const TRANSLATIONS: Record<LanguageCode, TranslationStrings> = {
  en: {
    brandSubtitle: 'Smart Tomato Disease Detection & Agricultural Advisory',
    navHome: 'Dashboard',
    navDetect: 'Detect Disease',
    navResults: 'Results',
    navAsk: 'Ask a Question',
    navSchemes: 'Government Schemes',
    navMarketPrices: 'Market Prices',
    navHowItWorks: 'How It Works',
    navAbout: 'About',
    navLogin: 'Login',
    navLogout: 'Logout',
    secIdentification: '1. Disease Identification',
    secSymptoms: '2. What are the Symptoms?',
    secCauses: '3. Why Does This Disease Occur?',
    secSpread: '4. How Does It Spread?',
    secConditions: 'Conditions That Favour It',
    secPrecautions: '5. What Precautions Should I Take?',
    secManagement: '6. Recommended Safe Management',
    secEvidence: '7. Supporting Agricultural Evidence',
    secSafety: '8. Important Safety Information',
    healthyHeadline: 'The model prediction indicates a healthy-looking tomato leaf.',
    healthyNote: 'This visual screening does not prove the plant is disease-free, and healthy-class reference evidence is not yet in KisanAI’s approved knowledge base. Keep monitoring plants and consult an agricultural expert if symptoms appear.',
    unsupportedDiseaseNote: 'KisanAI currently lacks sufficient approved evidence to provide a verified advisory for this condition. Please seek confirmation from a local agricultural expert.',
    technicalDetailsToggle: 'View technical verification details (for reviewers)',
    originalEnglishExcerptLabel: 'Original English source excerpt',
    citationVerifiedLabel: 'Source verified',
    evidenceFallbackBadge: 'Verified Evidence Guide',
    aiSummaryBadge: 'AI Summary (Evidence-Grounded)',
    languageLabel: 'Language',
    heroTitle: 'AI-Powered Support for Tomato Farmers',
    heroDescription:
      'Upload a tomato leaf photo, get a possible disease prediction, and receive evidence-based guidance for better crop health.',
    heroFeature1: 'Detect Tomato Diseases',
    heroFeature2: 'Get Agricultural Guidance',
    heroFeature3: 'Multilingual Support',
    uploadCardTitle: 'Upload Tomato Leaf Image',
    uploadFormatsHint: 'Supports JPG, JPEG, PNG, WEBP and BMP images (up to 10 MB)',
    uploadDropPrompt: 'Drag and drop a tomato leaf photo here, or browse your device',
    uploadBrowseBtn: 'Browse File',
    uploadRemoveBtn: 'Remove',
    uploadChangeBtn: 'Change Image',
    uploadDetectBtn: 'Detect Disease',
    uploadAnalyzingBtn: 'Analyzing...',
    uploadInvalidType: 'Unsupported image format. Please choose a JPG, JPEG, PNG, WEBP, or BMP photo.',
    uploadTooLarge: 'Image exceeds the 10 MB size limit. Please upload a smaller photo.',
    feature1Title: 'Clean & Clear Photo',
    feature1Desc: 'Automatic checks catch blank, blurry, dark, or overexposed photos before screening.',
    feature2Title: 'Evidence-Based Advice',
    feature2Desc: 'Guidance is grounded only in approved agricultural documents with visible citations.',
    feature3Title: 'Know the Limitations',
    feature3Desc: 'Model scores are uncalibrated indicators, not confirmed lab diagnoses.',
    feature4Title: 'Ask Agricultural Questions',
    feature4Desc: 'Ask tomato disease or crop care questions in English, Hindi, or Telugu.',
    importantNoticePrefix: 'Important:',
    importantNoticeText:
      'KisanAI provides a possible disease prediction based on the leaf image. It is not a guaranteed diagnosis. For severe or persistent issues, consult a local agricultural expert or extension officer.',
    howTitle: 'How KisanAI Works',
    howSubtitle: 'A safety-first pipeline from leaf image to traceable agricultural guidance.',
    howStep1Title: '1. Quality & Leaf Screening',
    howStep1Desc: 'Checks image clarity and exposure, then runs EfficientNet-B0 with uncertainty checks.',
    howStep2Title: '2. Evidence Retrieval',
    howStep2Desc: 'Matches your question and predicted class against safety-approved tomato records only.',
    howStep3Title: '3. Grounded Advisory & Citations',
    howStep3Desc: 'Explains retrieved facts in plain language with citations, or abstains when unsure.',
    aboutTitle: 'About KisanAI',
    aboutDesc:
      'Developed at KLH University (Department of AI & DS, 2026–2027) as a tomato-focused, evidence-grounded agricultural decision-support system. KisanAI currently uses a safety-reviewed 8-chunk English knowledge base and never invents pesticide dosages.',
    aboutSupportedTitle: 'Currently Evidence-Supported Classes',
    aboutUnsupportedTitle: 'Temporarily Unsupported (Abstains Safely)',
    detectPageTitle: 'Disease Detection',
    detectPageSubtitle: 'Upload a clear, well-lit tomato leaf photograph to inspect prediction results and supporting evidence.',
    detectQuestionLabel: 'Optional Question (English, Hindi, or Telugu)',
    detectQuestionPlaceholder: 'e.g., What symptoms should I check on lower leaves?',
    detectAnalyzeBtn: 'Analyze & Get Advisory',
    detectPredictBtn: 'Predict Only',
    detectFullAnalyzeBtn: 'Analyze + Evidence',
    detectViewResultsBtn: 'Open Full Results Page',
    detectEmptyTitle: 'No Analysis Yet',
    detectEmptyDesc: 'Upload a tomato leaf image on the left and click Analyze & Get Advisory to view structured results here.',
    resultsPageTitle: 'Disease Analysis Results',
    resultsPageSubtitle: 'Separated view of prediction, retrieved evidence, conditional advisory, and safety validation.',
    resultsEmptyTitle: 'No Analysis Loaded',
    resultsEmptyDesc: 'Upload a tomato leaf image on the Detect Disease page to view separated analysis results here.',
    resultsAnalysisStatusLabel: 'Analysis Status',
    topPredictionsHeading: 'Top Model Class Scores (Uncalibrated)',
    safetyValidationHeading: 'Safety Validation Summary',
    svEntryGuardLabel: 'Entry Guard Passed',
    svLlmCalledLabel: 'LLM Called',
    svProviderLabel: 'Provider Used',
    svCitationsVerifiedLabel: 'Citations Verified',
    svReasonLabel: 'Decision Reason',
    svIndicatorsLabel: 'Safety Filter Indicators',
    svDroppedCitationsLabel: 'Dropped Invalid Citations',
    svYes: 'Yes',
    svNo: 'No',
    systemStatusTitle: 'System & Integration Status',
    backendChecking: 'Checking backend...',
    backendOnline: 'Backend reachable',
    backendOffline: 'Backend unreachable',
    authPendingNote: 'Account authentication is not implemented in the backend yet. Pages are accessible directly for development review without claiming login succeeded.',
    resultHeading: 'Analysis Result',
    predictedDiseaseLabel: 'Predicted Disease',
    predictionStatusLabel: 'Prediction Status',
    modelScoreLabel: 'Model Score (Uncalibrated)',
    uncertaintyStatusLabel: 'Uncertainty Status',
    predictionMarginLabel: 'Top-1 / Top-2 Margin',
    entropyLabel: 'Normalized Entropy',
    uncalibratedNote: 'Uncalibrated softmax model score — not a confirmed probability or lab diagnosis.',
    limitationsHeading: 'Prediction Limitations',
    limitationsText:
      'This AI prediction is based solely on visual patterns in the uploaded leaf image. It is not a laboratory-confirmed diagnosis (such as ELISA or PCR testing). Always verify severe or spreading symptoms with a local agricultural officer.',
    advisoryHeading: 'Agricultural Advisory',
    advisoryMeaningLabel: 'What It Means',
    advisoryActionsLabel: 'Recommended Actions',
    advisoryPrecautionsLabel: 'Precautions',
    advisoryExpertLabel: 'When Expert Assistance Is Needed',
    advisoryUnsupportedTopicsLabel: 'Not Covered by Current Evidence',
    advisoryDisabledNotice:
      'AI-generated advisory summaries are currently disabled on the backend. Approved source excerpts are displayed below without fabricating advice.',
    advisoryReturnedLangPrefix: 'Response language returned by backend:',
    advisoryEnglishFallbackNote:
      'Note: Active source documents are currently stored in English. Excerpts are shown faithfully without fabricating translations.',
    evidenceHeading: 'Supporting Evidence',
    evidenceEmpty: 'No approved supporting evidence was retrieved for this request.',
    evidenceSourceLabel: 'Source',
    evidenceCitationLabel: 'Citation',
    evidenceOpenSource: 'Open source document',
    safetyHeading: 'Safety Notice',
    safetyText:
      'KisanAI provides decision support grounded in approved agricultural documents and does not replace field inspection, expert agronomic consultation, or laboratory testing. No pesticide dosage or chemical prescription is generated.',
    statusAccepted: 'Accepted',
    statusUncertain: 'Uncertain — Clearer Photo Needed',
    statusAbstained: 'Abstained — Cannot Rely on Prediction',
    statusUnsupportedClass: 'Unsupported Class — Advisory Withheld',
    statusOutOfDomain: 'Out of Domain Question',
    statusAmbiguous: 'Ambiguous Question — Please Clarify',
    statusInsufficient: 'Insufficient Evidence',
    statusEmptyIndex: 'Evidence Index Empty',
    statusLlmDisabled: 'LLM Advisory Disabled',
    statusProviderUnavailable: 'Advisory Provider Unavailable',
    statusBlockedUnsafe: 'Generated Text Blocked by Safety Filter',
    askPageTitle: 'Ask a Question',
    askPageSubtitle: 'Ask tomato leaf disease, pest, or crop-care questions grounded in approved agricultural evidence.',
    askInputLabel: 'Your Agricultural Question',
    askInputPlaceholder: 'Ask about tomato leaf spots, early blight, spider mites, or nursery hygiene...',
    askSendBtn: 'Send',
    askSendingBtn: 'Sending...',
    askEmptyTitle: 'Ready for Your Question',
    askEmptyDesc: 'Type a tomato agriculture question above and select your preferred language. Responses are single-turn and not stored.',
    askUserQuestionLabel: 'Your Question',
    askResponseLabel: 'KisanAI Response',
    askNoAdviceFallback: 'No generated advisory text was returned. Review the safety notice and verified source excerpts below.',
    askScopeNote: 'Single-turn Q&A only — no conversation history is stored, and no fake responses are shown.',
    errorGenericTitle: 'Could Not Complete Request',
    errorTimeout: 'The backend request timed out. Please try again shortly.',
    errorNetwork: 'Unable to reach the KisanAI backend server. Confirm FastAPI is running and CORS is enabled.',
    footerCredit: 'KisanAI · KLH University · AI & DS · Tomato Disease Decision Support',
  },
  hi: {
    brandSubtitle: 'स्मार्ट टमाटर रोग पहचान और कृषि सलाह',
    navHome: 'डैशबोर्ड',
    navDetect: 'रोग पहचानें',
    navResults: 'परिणाम',
    navAsk: 'प्रश्न पूछें',
    navSchemes: 'सरकारी योजनाएं',
    navMarketPrices: 'मंडी भाव',
    navHowItWorks: 'यह कैसे काम करता है',
    navAbout: 'परिचय',
    navLogin: 'लॉगिन',
    navLogout: 'लॉगआउट',
    secIdentification: '1. रोग की पहचान',
    secSymptoms: '2. इसके लक्षण क्या हैं?',
    secCauses: '3. यह रोग क्यों होता है?',
    secSpread: '4. यह कैसे फैलता है?',
    secConditions: 'अनुकूल परिस्थितियाँ',
    secPrecautions: '5. मुझे क्या सावधानियां बरतनी चाहिए?',
    secManagement: '6. सुरक्षित प्रबंधन सुझाव',
    secEvidence: '7. सहायक कृषि साक्ष्य',
    secSafety: '8. महत्वपूर्ण सुरक्षा जानकारी',
    healthyHeadline: 'मॉडल का अनुमान एक स्वस्थ दिखने वाली टमाटर की पत्ती दर्शाता है।',
    healthyNote: 'यह दृश्य जांच यह साबित नहीं करती कि पौधा पूरी तरह रोगमुक्त है, और स्वस्थ वर्ग के लिए स्वीकृत साक्ष्य अभी ज्ञानकोश में नहीं हैं। पौधों की निगरानी जारी रखें और लक्षण दिखने पर कृषि विशेषज्ञ से सलाह लें।',
    unsupportedDiseaseNote: 'KisanAI के पास अभी इस स्थिति पर सत्यापित सलाह देने के लिए पर्याप्त स्वीकृत साक्ष्य नहीं हैं। कृपया स्थानीय कृषि विशेषज्ञ से पुष्टि करें।',
    technicalDetailsToggle: 'तकनीकी सत्यापन विवरण देखें (समीक्षकों के लिए)',
    originalEnglishExcerptLabel: 'मूल अंग्रेज़ी स्रोत अंश',
    citationVerifiedLabel: 'स्रोत सत्यापित',
    evidenceFallbackBadge: 'सत्यापित साक्ष्य मार्गदर्शिका',
    aiSummaryBadge: 'AI सारांश (साक्ष्य-आधारित)',
    languageLabel: 'भाषा',
    heroTitle: 'टमाटर किसानों के लिए AI-आधारित सहायता',
    heroDescription:
      'टमाटर की पत्ती की फोटो अपलोड करें, संभावित रोग की पहचान प्राप्त करें और बेहतर फसल स्वास्थ्य के लिए साक्ष्य-आधारित मार्गदर्शन पाएं।',
    heroFeature1: 'टमाटर के रोग पहचानें',
    heroFeature2: 'कृषि मार्गदर्शन प्राप्त करें',
    heroFeature3: 'बहुभाषी सहायता',
    uploadCardTitle: 'टमाटर की पत्ती की फोटो अपलोड करें',
    uploadFormatsHint: 'JPG, JPEG, PNG, WEBP और BMP फोटो समर्थित हैं (अधिकतम 10 MB)',
    uploadDropPrompt: 'टमाटर की पत्ती की फोटो यहाँ खींचकर छोड़ें, या डिवाइस से चुनें',
    uploadBrowseBtn: 'फ़ाइल चुनें',
    uploadRemoveBtn: 'हटाएं',
    uploadChangeBtn: 'फोटो बदलें',
    uploadDetectBtn: 'रोग पहचानें',
    uploadAnalyzingBtn: 'विश्लेषण जारी...',
    uploadInvalidType: 'असमर्थित फोटो प्रारूप। कृपया JPG, JPEG, PNG, WEBP या BMP फोटो चुनें।',
    uploadTooLarge: 'फोटो का आकार 10 MB से अधिक है। कृपया छोटी फोटो अपलोड करें।',
    feature1Title: 'स्पष्ट और साफ़ फोटो',
    feature1Desc: 'जांच से पहले धुंधली, खाली, बहुत गहरी या अत्यधिक चमकदार फोटो स्वतः रोकी जाती हैं।',
    feature2Title: 'साक्ष्य-आधारित सलाह',
    feature2Desc: 'सलाह केवल स्वीकृत कृषि दस्तावेज़ों और स्पष्ट स्रोतों पर आधारित है।',
    feature3Title: 'सीमाओं को समझें',
    feature3Desc: 'मॉडल स्कोर केवल संकेतक है, यह लैब-पुष्ट निदान नहीं है।',
    feature4Title: 'कृषि प्रश्न पूछें',
    feature4Desc: 'अंग्रेज़ी, हिंदी या तेलुगु में टमाटर रोग और फसल देखभाल पर प्रश्न पूछें।',
    importantNoticePrefix: 'महत्वपूर्ण:',
    importantNoticeText:
      'KisanAI पत्ती की फोटो के आधार पर संभावित रोग का अनुमान देता है। यह निश्चित निदान नहीं है। गंभीर या लगातार समस्या होने पर स्थानीय कृषि विशेषज्ञ से संपर्क करें।',
    howTitle: 'KisanAI कैसे काम करता है',
    howSubtitle: 'पत्ती की फोटो से सत्यापित कृषि मार्गदर्शन तक सुरक्षित प्रक्रिया।',
    howStep1Title: '1. गुणवत्ता और पत्ती जांच',
    howStep1Desc: 'फोटो की स्पष्टता जांचकर अनिश्चितता विश्लेषण सहित EfficientNet-B0 चलाता है।',
    howStep2Title: '2. साक्ष्य खोज',
    howStep2Desc: 'आपके प्रश्न और संभावित रोग वर्ग को स्वीकृत टमाटर दस्तावेज़ों से मिलाता है।',
    howStep3Title: '3. स्रोत-सहित सलाह',
    howStep3Desc: 'स्वीकृत स्रोतों के आधार पर सरल मार्गदर्शन देता है या साक्ष्य न होने पर रुक जाता है।',
    aboutTitle: 'KisanAI के बारे में',
    aboutDesc:
      'केएलएच विश्वविद्यालय (AI & DS, 2026–2027) में विकसित टमाटर-केंद्रित साक्ष्य-आधारित कृषि सहायता प्रणाली। यह प्रणाली कभी भी असत्यापित कीटनाशक मात्रा नहीं सुझाती।',
    aboutSupportedTitle: 'वर्तमान में साक्ष्य-समर्थित वर्ग',
    aboutUnsupportedTitle: 'अस्थायी रूप से असमर्थित (सुरक्षित रूप से रोका गया)',
    detectPageTitle: 'रोग पहचान',
    detectPageSubtitle: 'अनुमान और सहायक साक्ष्य देखने के लिए स्पष्ट, अच्छी रोशनी वाली टमाटर पत्ती की फोटो अपलोड करें।',
    detectQuestionLabel: 'वैकल्पिक प्रश्न (अंग्रेज़ी, हिंदी या तेलुगु)',
    detectQuestionPlaceholder: 'उदा., निचली पत्तियों पर कौन से लक्षण देखने चाहिए?',
    detectAnalyzeBtn: 'विश्लेषण करें और सलाह लें',
    detectPredictBtn: 'केवल अनुमान',
    detectFullAnalyzeBtn: 'विश्लेषण + साक्ष्य',
    detectViewResultsBtn: 'पूर्ण परिणाम पृष्ठ खोलें',
    detectEmptyTitle: 'अभी कोई विश्लेषण नहीं',
    detectEmptyDesc: 'बाईं ओर पत्ती की फोटो अपलोड करें और परिणाम देखने के लिए विश्लेषण बटन दबाएं।',
    resultsPageTitle: 'रोग विश्लेषण परिणाम',
    resultsPageSubtitle: 'अनुमान, प्राप्त साक्ष्य, सलाह और सुरक्षा जांच का अलग-अलग विवरण।',
    resultsEmptyTitle: 'कोई विश्लेषण उपलब्ध नहीं',
    resultsEmptyDesc: 'विस्तृत परिणाम देखने के लिए रोग पहचान पृष्ठ से पत्ती की फोटो अपलोड करें।',
    resultsAnalysisStatusLabel: 'विश्लेषण स्थिति',
    topPredictionsHeading: 'शीर्ष मॉडल वर्ग स्कोर (अनकैलिब्रेटेड)',
    safetyValidationHeading: 'सुरक्षा जांच सारांश',
    svEntryGuardLabel: 'प्रवेश जांच सफल',
    svLlmCalledLabel: 'LLM कॉल किया गया',
    svProviderLabel: 'प्रदाता',
    svCitationsVerifiedLabel: 'उद्धरण सत्यापित',
    svReasonLabel: 'निर्णय कारण',
    svIndicatorsLabel: 'सुरक्षा फ़िल्टर संकेत',
    svDroppedCitationsLabel: 'हटाए गए अमान्य उद्धरण',
    svYes: 'हाँ',
    svNo: 'नहीं',
    systemStatusTitle: 'सिस्टम और एकीकरण स्थिति',
    backendChecking: 'बैकएंड जांच जारी...',
    backendOnline: 'बैकएंड उपलब्ध है',
    backendOffline: 'बैकएंड अनुपलब्ध है',
    authPendingNote: 'बैकएंड में खाता प्रमाणीकरण अभी उपलब्ध नहीं है। पृष्ठ विकास समीक्षा के लिए सीधे खुले हैं।',
    resultHeading: 'विश्लेषण परिणाम',
    predictedDiseaseLabel: 'अनुमानित रोग',
    predictionStatusLabel: 'अनुमान स्थिति',
    modelScoreLabel: 'मॉडल स्कोर (अनकैलिब्रेटेड)',
    uncertaintyStatusLabel: 'अनिश्चितता स्थिति',
    predictionMarginLabel: 'टॉप-1 / टॉप-2 अंतर',
    entropyLabel: 'सामान्यीकृत एन्ट्रॉपी',
    uncalibratedNote: 'यह अनकैलिब्रेटेड सॉफ्टमैक्स स्कोर है — निश्चित प्रायिकता या लैब निदान नहीं।',
    limitationsHeading: 'अनुमान की सीमाएं',
    limitationsText:
      'यह AI अनुमान केवल अपलोड की गई पत्ती के दृश्य पैटर्न पर आधारित है। यह लैब-पुष्ट निदान (जैसे ELISA या PCR) नहीं है। गंभीर लक्षणों की पुष्टि कृषि अधिकारी से कराएं।',
    advisoryHeading: 'कृषि सलाह',
    advisoryMeaningLabel: 'इसका क्या अर्थ है',
    advisoryActionsLabel: 'अनुशंसित कदम',
    advisoryPrecautionsLabel: 'सावधानियां',
    advisoryExpertLabel: 'विशेषज्ञ सहायता कब लें',
    advisoryUnsupportedTopicsLabel: 'वर्तमान साक्ष्य में शामिल नहीं',
    advisoryDisabledNotice:
      'बैकएंड पर AI-जनित सलाह सारांश अभी बंद है। नीचे केवल स्वीकृत स्रोत अंश दिखाए गए हैं।',
    advisoryReturnedLangPrefix: 'बैकएंड द्वारा लौटाई गई भाषा:',
    advisoryEnglishFallbackNote:
      'नोट: वर्तमान स्वीकृत स्रोत दस्तावेज़ अंग्रेज़ी में हैं। बिना अनुमान के मूल अंश दिखाए गए हैं।',
    evidenceHeading: 'सहायक साक्ष्य',
    evidenceEmpty: 'इस अनुरोध के लिए कोई स्वीकृत सहायक साक्ष्य नहीं मिला।',
    evidenceSourceLabel: 'स्रोत',
    evidenceCitationLabel: 'उद्धरण',
    evidenceOpenSource: 'स्रोत दस्तावेज़ खोलें',
    safetyHeading: 'सुरक्षा सूचना',
    safetyText:
      'KisanAI केवल निर्णय सहायता देता है और कृषि विशेषज्ञ की जांच या लैब परीक्षण का विकल्प नहीं है। कोई कीटनाशक मात्रा नहीं सुझाई जाती।',
    statusAccepted: 'स्वीकृत',
    statusUncertain: 'अनिश्चित — स्पष्ट फोटो आवश्यक',
    statusAbstained: 'रोका गया — अनुमान विश्वसनीय नहीं',
    statusUnsupportedClass: 'असमर्थित वर्ग — सलाह रोकी गई',
    statusOutOfDomain: 'कृषि क्षेत्र से बाहर का प्रश्न',
    statusAmbiguous: 'अस्पष्ट प्रश्न — कृपया स्पष्ट करें',
    statusInsufficient: 'अपर्याप्त साक्ष्य',
    statusEmptyIndex: 'साक्ष्य संग्रह खाली है',
    statusLlmDisabled: 'LLM सलाह बंद है',
    statusProviderUnavailable: 'सलाह सेवा अनुपलब्ध',
    statusBlockedUnsafe: 'सुरक्षा जांच द्वारा रोका गया',
    askPageTitle: 'प्रश्न पूछें',
    askPageSubtitle: 'स्वीकृत कृषि साक्ष्यों पर आधारित टमाटर रोग, कीट और फसल देखभाल प्रश्न पूछें।',
    askInputLabel: 'आपका कृषि प्रश्न',
    askInputPlaceholder: 'टमाटर पत्ती के धब्बे, अगेती झुलसा या मकड़ी के बारे में पूछें...',
    askSendBtn: 'भेजें',
    askSendingBtn: 'भेजा जा रहा है...',
    askEmptyTitle: 'आपका प्रश्न पूछने के लिए तैयार',
    askEmptyDesc: 'ऊपर अपना प्रश्न लिखें और भाषा चुनें। यह एकल-प्रश्न इंटरफ़ेस है और चैट सहेजी नहीं जाती।',
    askUserQuestionLabel: 'आपका प्रश्न',
    askResponseLabel: 'KisanAI उत्तर',
    askNoAdviceFallback: 'कोई जनित सलाह प्राप्त नहीं हुई। नीचे दी गई सुरक्षा सूचना और स्रोत अंश देखें।',
    askScopeNote: 'केवल एकल प्रश्न — कोई वार्तालाप इतिहास सहेजा नहीं जाता।',
    errorGenericTitle: 'अनुरोध पूरा नहीं हो सका',
    errorTimeout: 'सर्वर से समय पर उत्तर नहीं मिला। कृपया पुनः प्रयास करें।',
    errorNetwork: 'KisanAI बैकएंड सर्वर से संपर्क नहीं हो सका। जांचें कि FastAPI चल रहा है।',
    footerCredit: 'KisanAI · KLH University · AI & DS · टमाटर रोग निर्णय सहायता',
  },
  te: {
    brandSubtitle: 'స్మార్ట్ టమాటా వ్యాధి గుర్తింపు & వ్యవసాయ సలహా',
    navHome: 'డాష్‌బోర్డ్',
    navDetect: 'వ్యాధి గుర్తించండి',
    navResults: 'ఫలితాలు',
    navAsk: 'ప్రశ్న అడగండి',
    navSchemes: 'ప్రభుత్వ పథకాలు',
    navMarketPrices: 'మార్కెట్ ధరలు',
    navHowItWorks: 'ఇది ఎలా పనిచేస్తుంది',
    navAbout: 'గురించి',
    navLogin: 'లాగిన్',
    navLogout: 'లాగౌట్',
    secIdentification: '1. వ్యాధి గుర్తింపు',
    secSymptoms: '2. లక్షణాలు ఏమిటి?',
    secCauses: '3. ఈ వ్యాధి ఎందుకు వస్తుంది?',
    secSpread: '4. ఇది ఎలా వ్యాపిస్తుంది?',
    secConditions: 'అనుకూల పరిస్థితులు',
    secPrecautions: '5. నేను ఏ జాగ్రత్తలు తీసుకోవాలి?',
    secManagement: '6. సురక్షిత యాజమాన్య సూచనలు',
    secEvidence: '7. సహాయక వ్యవసాయ ఆధారాలు',
    secSafety: '8. ముఖ్యమైన భద్రతా సమాచారం',
    healthyHeadline: 'మోడల్ అంచనా ఆరోగ్యకరంగా కనిపిస్తున్న టమాటా ఆకును సూచిస్తుంది.',
    healthyNote: 'ఈ దృశ్య పరిశీలన మొక్క పూర్తిగా వ్యాధిరహితమని నిరూపించదు మరియు ఆరోగ్యకరమైన తరగతికి ఆమోదించిన ఆధారాలు ఇంకా లేవు. పంటను గమనిస్తూ ఉండి లక్షణాలు కనిపిస్తే వ్యవసాయ నిపుణుడిని సంప్రదించండి.',
    unsupportedDiseaseNote: 'ఈ వ్యాధికి ధృవీకరించిన సలహా ఇవ్వడానికి KisanAI వద్ద ప్రస్తుతం తగినంత ఆమోదించిన ఆధారాలు లేవు. దయచేసి స్థానిక వ్యవసాయ నిపుణుడిని సంప్రదించండి.',
    technicalDetailsToggle: 'సాంకేతిక ధృవీకరణ వివరాలు చూడండి (సమీక్షకుల కోసం)',
    originalEnglishExcerptLabel: 'అసలు ఇంగ్లీష్ మూల భాగం',
    citationVerifiedLabel: 'మూలం ధృవీకరించబడింది',
    evidenceFallbackBadge: 'ధృవీకరించిన ఆధార మార్గదర్శిని',
    aiSummaryBadge: 'AI సారాంశం (ఆధార-ఆధారితం)',
    languageLabel: 'భాష',
    heroTitle: 'టమాటా రైతులకు AI-ఆధారిత సహాయం',
    heroDescription:
      'టమాటా ఆకు ఫోటోను అప్‌లోడ్ చేసి, సంభావ్య వ్యాధి అంచనా మరియు మెరుగైన పంట ఆరోగ్యం కోసం ఆధారాలతో కూడిన మార్గదర్శకత్వం పొందండి.',
    heroFeature1: 'టమాటా వ్యాధులను గుర్తించండి',
    heroFeature2: 'వ్యవసాయ మార్గదర్శకత్వం పొందండి',
    heroFeature3: 'బహుభాషా మద్దతు',
    uploadCardTitle: 'టమాటా ఆకు ఫోటోను అప్‌లోడ్ చేయండి',
    uploadFormatsHint: 'JPG, JPEG, PNG, WEBP మరియు BMP ఫోటోలు అనుమతించబడతాయి (గరిష్టం 10 MB)',
    uploadDropPrompt: 'టమాటా ఆకు ఫోటోను ఇక్కడ డ్రాగ్ & డ్రాప్ చేయండి లేదా ఫైల్ ఎంచుకోండి',
    uploadBrowseBtn: 'ఫైల్ ఎంచుకోండి',
    uploadRemoveBtn: 'తొలగించు',
    uploadChangeBtn: 'ఫోటో మార్చు',
    uploadDetectBtn: 'వ్యాధి గుర్తించండి',
    uploadAnalyzingBtn: 'విశ్లేషణ జరుగుతోంది...',
    uploadInvalidType: 'అనుమతించని ఫోటో ఫార్మాట్. దయచేసి JPG, JPEG, PNG, WEBP లేదా BMP ఎంచుకోండి.',
    uploadTooLarge: 'ఫోటో పరిమాణం 10 MB కంటే ఎక్కువగా ఉంది. దయచేసి చిన్న ఫోటో అప్‌లోడ్ చేయండి.',
    feature1Title: 'స్పష్టమైన ఫోటో',
    feature1Desc: 'పరీక్షకు ముందే ఖాళీ, మసక, చీకటి లేదా ఎక్కువ వెలుతురు ఉన్న ఫోటోలు ఆపబడతాయి.',
    feature2Title: 'ఆధారాలతో కూడిన సలహా',
    feature2Desc: 'ఆమోదించిన వ్యవసాయ పత్రాలు మరియు స్పష్టమైన మూలాల ఆధారంగానే సలహా ఇవ్వబడుతుంది.',
    feature3Title: 'పరిమితులను తెలుసుకోండి',
    feature3Desc: 'మోడల్ స్కోర్ కేవలం సూచిక మాత్రమే — ఇది ల్యాబ్ నిర్ధారణ కాదు.',
    feature4Title: 'వ్యవసాయ ప్రశ్నలు అడగండి',
    feature4Desc: 'ఇంగ్లీష్, హిందీ లేదా తెలుగులో టమాటా వ్యాధి మరియు సాగు ప్రశ్నలు అడగండి.',
    importantNoticePrefix: 'ముఖ్యమైనది:',
    importantNoticeText:
      'KisanAI ఆకు ఫోటో ఆధారంగా సంభావ్య వ్యాధి అంచనాను అందిస్తుంది. ఇది ఖచ్చితమైన నిర్ధారణ కాదు. తీవ్రమైన సమస్యలకు స్థానిక వ్యవసాయ అధికారిని సంప్రదించండి.',
    howTitle: 'KisanAI ఎలా పనిచేస్తుంది',
    howSubtitle: 'ఆకు ఫోటో నుండి ఆధారాలతో కూడిన వ్యవసాయ మార్గదర్శకత్వం వరకు సురక్షిత ప్రక్రియ.',
    howStep1Title: '1. నాణ్యత & ఆకు పరీక్ష',
    howStep1Desc: 'ఫోటో నాణ్యతను తనిఖీ చేసి అనిశ్చితి పరీక్షలతో EfficientNet-B0 ను నడుపుతుంది.',
    howStep2Title: '2. ఆధారాల సేకరణ',
    howStep2Desc: 'మీ ప్రశ్న మరియు అంచనా వేసిన తరగతిని ఆమోదించిన టమాటా పత్రాలతో పోలుస్తుంది.',
    howStep3Title: '3. మూలాలతో కూడిన సలహా',
    howStep3Desc: 'ఆమోదించిన మూలాల ఆధారంగా సరళంగా వివరిస్తుంది లేదా ఆధారాలు లేకపోతే ఆగిపోతుంది.',
    aboutTitle: 'KisanAI గురించి',
    aboutDesc:
      'KLH విశ్వవిద్యాలయం (AI & DS, 2026–2027)లో రూపొందించిన టమాటా-కేంద్రీకృత వ్యవసాయ సహాయ వ్యవస్థ. ఇది ఎప్పుడూ ధృవీకరించని పురుగుమందు మోతాదులను సూచించదు.',
    aboutSupportedTitle: 'ప్రస్తుతం ఆధారాలు ఉన్న తరగతులు',
    aboutUnsupportedTitle: 'తాత్కాలికంగా మద్దతు లేని తరగతులు',
    detectPageTitle: 'వ్యాధి గుర్తింపు',
    detectPageSubtitle: 'అంచనా ఫలితాలు మరియు ఆధారాలు చూడటానికి స్పష్టమైన టమాటా ఆకు ఫోటోను అప్‌లోడ్ చేయండి.',
    detectQuestionLabel: 'ఐచ్ఛిక ప్రశ్న (ఇంగ్లీష్, హిందీ లేదా తెలుగు)',
    detectQuestionPlaceholder: 'ఉదా., దిగువ ఆకులపై ఏ లక్షణాలను గమనించాలి?',
    detectAnalyzeBtn: 'విశ్లేషించి సలహా పొందండి',
    detectPredictBtn: 'అంచనా మాత్రమే',
    detectFullAnalyzeBtn: 'విశ్లేషణ + ఆధారాలు',
    detectViewResultsBtn: 'పూర్తి ఫలితాల పేజీ తెరవండి',
    detectEmptyTitle: 'ఇంకా విశ్లేషణ లేదు',
    detectEmptyDesc: 'ఎడమ వైపు టమాటా ఆకు ఫోటోను అప్‌లోడ్ చేసి విశ్లేషణ బటన్ నొక్కండి.',
    resultsPageTitle: 'వ్యాధి విశ్లేషణ ఫలితాలు',
    resultsPageSubtitle: 'అంచనా, ఆధారాలు, సలహా మరియు భద్రతా తనిఖీ వేర్వేరుగా చూపబడతాయి.',
    resultsEmptyTitle: 'ఫలితాలు అందుబాటులో లేవు',
    resultsEmptyDesc: 'పూర్తి ఫలితాల కోసం వ్యాధి గుర్తింపు పేజీలో ఆకు ఫోటోను అప్‌లోడ్ చేయండి.',
    resultsAnalysisStatusLabel: 'విశ్లేషణ స్థితి',
    topPredictionsHeading: 'టాప్ మోడల్ స్కోర్లు (అన్‌కాలిబ్రేటెడ్)',
    safetyValidationHeading: 'భద్రతా తనిఖీ సారాంశం',
    svEntryGuardLabel: 'ఎంట్రీ గార్డ్ ఉత్తీర్ణత',
    svLlmCalledLabel: 'LLM పిలవబడింది',
    svProviderLabel: 'ప్రొవైడర్',
    svCitationsVerifiedLabel: 'ఉల్లేఖనాలు ధృవీకరించబడ్డాయి',
    svReasonLabel: 'నిర్ణయ కారణం',
    svIndicatorsLabel: 'భద్రతా ఫిల్టర్ సూచికలు',
    svDroppedCitationsLabel: 'తొలగించిన చెల్లని ఉల్లేఖనాలు',
    svYes: 'అవును',
    svNo: 'కాదు',
    systemStatusTitle: 'సిస్టమ్ & ఇంటిగ్రేషన్ స్థితి',
    backendChecking: 'బ్యాకెండ్ తనిఖీ జరుగుతోంది...',
    backendOnline: 'బ్యాకెండ్ అందుబాటులో ఉంది',
    backendOffline: 'బ్యాకెండ్ అందుబాటులో లేదు',
    authPendingNote: 'బ్యాకెండ్‌లో ఖాతా ప్రామాణీకరణ ఇంకా అమలు కాలేదు. సమీక్ష కోసం పేజీలు నేరుగా అందుబాటులో ఉన్నాయి.',
    resultHeading: 'విశ్లేషణ ఫలితం',
    predictedDiseaseLabel: 'అంచనా వేసిన వ్యాధి',
    predictionStatusLabel: 'అంచనా స్థితి',
    modelScoreLabel: 'మోడల్ స్కోర్ (అన్‌కాలిబ్రేటెడ్)',
    uncertaintyStatusLabel: 'అనిశ్చితి స్థితి',
    predictionMarginLabel: 'టాప్-1 / టాప్-2 తేడా',
    entropyLabel: 'సాధారణీకరించిన ఎంట్రోపీ',
    uncalibratedNote: 'ఇది అన్‌కాలిబ్రేటెడ్ సాఫ్ట్‌మ్యాక్స్ స్కోర్ — ఖచ్చితమైన నిర్ధారణ కాదు.',
    limitationsHeading: 'అంచనా పరిమితులు',
    limitationsText:
      'ఈ AI అంచనా ఫోటోలోని దృశ్య నమూనాల ఆధారంగా మాత్రమే ఉంటుంది. ఇది ల్యాబ్ నిర్ధారణ (ELISA/PCR) కాదు. తీవ్రమైన లక్షణాలకు వ్యవసాయ నిపుణుడిని సంప్రదించండి.',
    advisoryHeading: 'వ్యవసాయ సలహా',
    advisoryMeaningLabel: 'దీని అర్థం ఏమిటి',
    advisoryActionsLabel: 'సూచించిన చర్యలు',
    advisoryPrecautionsLabel: 'జాగ్రత్తలు',
    advisoryExpertLabel: 'నిపుణుల సహాయం ఎప్పుడు అవసరం',
    advisoryUnsupportedTopicsLabel: 'ప్రస్తుత ఆధారాలలో లేనివి',
    advisoryDisabledNotice:
      'బ్యాకెండ్‌లో AI సలహా సారాంశాలు ప్రస్తుతం నిలిపివేయబడ్డాయి. దిగువన ఆమోదించిన మూల భాగాలు చూపబడ్డాయి.',
    advisoryReturnedLangPrefix: 'బ్యాకెండ్ తిరిగి ఇచ్చిన భాష:',
    advisoryEnglishFallbackNote:
      'గమనిక: ప్రస్తుత ఆమోదించిన మూల పత్రాలు ఇంగ్లీష్‌లో ఉన్నాయి. తప్పుడు అనువాదం లేకుండా అసలు భాగాలు చూపబడ్డాయి.',
    evidenceHeading: 'సహాయక ఆధారాలు',
    evidenceEmpty: 'ఈ అభ్యర్థనకు ఆమోదించిన సహాయక ఆధారాలు దొరకలేదు.',
    evidenceSourceLabel: 'మూలం',
    evidenceCitationLabel: 'ఉల్లేఖనం',
    evidenceOpenSource: 'మూల పత్రాన్ని తెరవండి',
    safetyHeading: 'భద్రతా గమనిక',
    safetyText:
      'KisanAI కేవలం నిర్ణయ సహాయాన్ని అందిస్తుంది మరియు నిపుణుల పరిశీలన లేదా ల్యాబ్ పరీక్షలకు ప్రత్యామ్నాయం కాదు. పురుగుమందు మోతాదులు ఇవ్వబడవు.',
    statusAccepted: 'ఆమోదించబడింది',
    statusUncertain: 'అనిశ్చితం — స్పష్టమైన ఫోటో అవసరం',
    statusAbstained: 'నిలిపివేయబడింది — అంచనాపై ఆధారపడలేము',
    statusUnsupportedClass: 'మద్దతు లేని తరగతి — సలహా ఇవ్వబడదు',
    statusOutOfDomain: 'వ్యవసాయ పరిధికి వెలుపలి ప్రశ్న',
    statusAmbiguous: 'అస్పష్టమైన ప్రశ్న — దయచేసి వివరించండి',
    statusInsufficient: 'తగినన్ని ఆధారాలు లేవు',
    statusEmptyIndex: 'ఆధారాల సేకరణ ఖాళీగా ఉంది',
    statusLlmDisabled: 'LLM సలహా నిలిపివేయబడింది',
    statusProviderUnavailable: 'సలహా సేవ అందుబాటులో లేదు',
    statusBlockedUnsafe: 'భద్రతా తనిఖీ ద్వారా నిలిపివేయబడింది',
    askPageTitle: 'ప్రశ్న అడగండి',
    askPageSubtitle: 'ఆమోదించిన వ్యవసాయ ఆధారాలతో కూడిన టమాటా వ్యాధి, పురుగు మరియు సాగు ప్రశ్నలు అడగండి.',
    askInputLabel: 'మీ వ్యవసాయ ప్రశ్న',
    askInputPlaceholder: 'టమాటా ఆకు మచ్చలు, ఎర్లీ బ్లైట్ లేదా నల్లి గురించి అడగండి...',
    askSendBtn: 'పంపు',
    askSendingBtn: 'పంపబడుతోంది...',
    askEmptyTitle: 'మీ ప్రశ్నకు సిద్ధంగా ఉంది',
    askEmptyDesc: 'పైన మీ ప్రశ్నను రాసి భాషను ఎంచుకోండి. చాట్ చరిత్ర నిల్వ చేయబడదు.',
    askUserQuestionLabel: 'మీ ప్రశ్న',
    askResponseLabel: 'KisanAI సమాధానం',
    askNoAdviceFallback: 'సలహా పాఠ్యం రాలేదు. దిగువ భద్రతా గమనిక మరియు ఆమోదించిన మూలాలను చూడండి.',
    askScopeNote: 'ఒకసారి ప్రశ్న-సమాధానం మాత్రమే — చరిత్ర నిల్వ చేయబడదు.',
    errorGenericTitle: 'అభ్యర్థన పూర్తి కాలేదు',
    errorTimeout: 'సర్వర్ నుండి సమయానికి స్పందన రాలేదు. దయచేసి మళ్లీ ప్రయత్నించండి.',
    errorNetwork: 'KisanAI బ్యాకెండ్ సర్వర్‌కు కనెక్ట్ కాలేకపోయింది. FastAPI నడుస్తోందో తనిఖీ చేయండి.',
    footerCredit: 'KisanAI · KLH University · AI & DS · టమాటా వ్యాధి నిర్ణయ సహాయం',
  },
};

export const SUPPORTED_DISEASES = [
  'Bacterial Spot',
  'Early Blight',
  'Septoria Leaf Spot',
  'Two-Spotted Spider Mite',
  'Tomato Yellow Leaf Curl Virus',
  'Tomato Mosaic Virus',
];

export const UNSUPPORTED_DISEASES = [
  'Late Blight',
  'Leaf Mold',
  'Target Spot',
  'Healthy',
];
