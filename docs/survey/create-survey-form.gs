/**
 * PCa mHealth: needs and acceptance survey (Google Forms).
 *
 * How to use it (full steps in docs/survey/README.md):
 *   1. Fill in the four lines under "1. Your details" below.
 *   2. Go to https://script.google.com, click "New project", delete what is
 *      there, paste this whole file, and click Save.
 *   3. Choose the function createSurvey in the bar at the top and click Run.
 *      Google asks you to allow access to your Forms and Sheets: allow it.
 *   4. Open View > Logs (or "Execution log"): it shows the link to send to
 *      people, the link to edit the form, and the link to the response sheet.
 *   5. When answers have come in, choose summariseResponses and click Run:
 *      a "Summary" tab appears in the response sheet. Run it again whenever
 *      you want the figures updated.
 *
 * The questions are built from the two frameworks in the research proposal:
 * the Technology Acceptance Model (perceived usefulness, ease of use,
 * intention to use; Davis, 1989) and the Health Belief Model (susceptibility,
 * severity, benefits, barriers; Becker, 1974). The form collects no names,
 * phone numbers, NRC numbers or e-mail addresses.
 */

// ---------------------------------------------------------------------------
// 1. Your details (shown to participants on the first page)
// ---------------------------------------------------------------------------
const RESEARCHER = '[Your full name], final-year student, BSc Computer Science, ZCAS University';
const SUPERVISOR = '[Supervisor name]';
const CONTACT = '[Your phone number or university e-mail]';
const ETHICS = '[Ethics approval reference, or "awaiting approval"]';

// ---------------------------------------------------------------------------
// 2. The questions
// ---------------------------------------------------------------------------
const AGREE = ['Strongly disagree', 'Disagree', 'Not sure', 'Agree', 'Strongly agree'];

const SURVEY = {
  title: 'Would a prostate cancer screening app help in Zambia? A short survey',
  description:
    'This survey is part of a final-year research project at ZCAS University. ' +
    'It asks whether a mobile health app for prostate cancer screening would be useful in Zambia, ' +
    'and what it should do. It takes about 10 minutes.',
  consent: {
    title: 'Information and consent',
    text: [
      'Researcher: ' + RESEARCHER + '. Supervisor: ' + SUPERVISOR + '. Contact: ' + CONTACT + '. Ethics approval: ' + ETHICS + '.',
      'What is this about? I am developing a research version of a phone app that helps clinics record prostate cancer screening, ' +
        'uses artificial intelligence (AI) to help clinicians read scans and biopsy slides, and gives men simple information about the prostate. ' +
        'I want to know whether people in Zambia would find it useful, and what it should do.',
      'Taking part is your choice. You can stop at any time by closing the page. Nothing you answer is linked to you: ' +
        'the form does not ask for your name, phone number, NRC number or e-mail address, so please do not write them in any answer.',
      'This survey is not a health check and gives no medical advice. If you have a health concern, please speak to a clinician.',
      'The answers are used only for the research report and are reported as totals, never one person at a time. ' +
        'Questions or complaints: the researcher or the supervisor at the contact above.',
    ].join('\n\n'),
    question: 'Do you agree to take part, and are you 18 years or older?',
    yes: 'Yes, I agree to take part and I am 18 or older',
    no: 'No',
  },
  about: {
    title: 'About you',
    items: [
      { type: 'choice', title: 'How is this form being filled in?', required: true,
        choices: ['By me, on my own', 'By the researcher, who asked me the questions (interview)'] },
      { type: 'role', title: 'Which best describes you?', required: true,
        health: 'I am a health worker', community: 'I am not a health worker (community member, patient or family member)' },
      { type: 'choice', title: 'Your age group', required: true,
        choices: ['18 to 29', '30 to 39', '40 to 49', '50 to 59', '60 to 69', '70 or older'] },
      { type: 'choice', title: 'Your sex', required: true, choices: ['Male', 'Female', 'Prefer not to say'] },
      { type: 'dropdown', title: 'Province where you live or work', required: true,
        choices: ['Central', 'Copperbelt', 'Eastern', 'Luapula', 'Lusaka', 'Muchinga', 'Northern', 'North-Western',
          'Southern', 'Western', 'Prefer not to say'] },
      { type: 'choice', title: 'Is the place where you live or work urban, peri-urban or rural?', required: true,
        choices: ['Urban (in a city or town)', 'Peri-urban (on the edge of a town)', 'Rural (in a village or farming area)'] },
      { type: 'choice', title: 'Your highest level of education', required: false,
        choices: ['None or some primary', 'Primary', 'Secondary', 'College or diploma', 'University degree', 'Postgraduate',
          'Prefer not to say'] },
      { type: 'checkbox', title: 'Which languages are you comfortable reading? (Tick all that apply)', required: false,
        choices: ['English', 'Bemba', 'Nyanja', 'Tonga', 'Lozi', 'Kaonde', 'Lunda', 'Luvale'], other: true },
      { type: 'choice', title: 'Do you use a smartphone?', required: true,
        choices: ['Yes, every day', 'Yes, sometimes', 'No, but someone in my home does', 'No'] },
      { type: 'choice', title: 'How often can you get on the internet where you live or work?', required: true,
        choices: ['Always or almost always', 'Often', 'Sometimes', 'Rarely', 'Never'] },
    ],
  },
  healthWorker: {
    title: 'For health workers: your work',
    items: [
      { type: 'dropdown', title: 'Your role', required: true,
        choices: ['Doctor', 'Clinical officer', 'Nurse or midwife', 'Laboratory scientist or technologist', 'Pathologist',
          'Radiographer or radiologist', 'Community health worker', 'Health records or IT', 'Other health worker'] },
      { type: 'dropdown', title: 'Where do you work?', required: true,
        choices: ['Health post', 'Rural health centre', 'Urban health centre or clinic', 'First-level (district) hospital',
          'Second-level (provincial or general) hospital', 'Third-level hospital (for example UTH or Ndola Teaching Hospital)',
          'Private clinic or hospital', 'Other'] },
      { type: 'choice', title: 'How many years have you worked in health care?', required: true,
        choices: ['Less than 2 years', '2 to 5 years', '6 to 10 years', 'More than 10 years'] },
      { type: 'choice', title: 'How often do you see men who should be checked for prostate problems?', required: true,
        choices: ['Every day', 'Every week', 'Every month', 'Rarely', 'Never'] },
      { type: 'checkbox', title: 'Which of these does your facility offer? (Tick all that apply)', required: false,
        choices: ['PSA blood test', 'Digital rectal examination (DRE)', 'Prostate ultrasound', 'MRI scan', 'Prostate biopsy',
          'Pathology (reading biopsy slides)', 'None of these'] },
      { type: 'choice', title: 'For your patients, about how long does it take from the first screening to a confirmed diagnosis?',
        required: false, choices: ['Less than 2 weeks', '2 to 4 weeks', '1 to 3 months', 'More than 3 months', "I don't know"] },
      { type: 'checkbox', title: 'What are the biggest problems in prostate cancer screening and diagnosis where you work? (Tick all that apply)',
        required: false,
        choices: ['Long waits for biopsy or pathology results', 'No specialist (urologist or radiologist or pathologist)',
          'No MRI or other scans', 'Patients lost to follow-up', 'Paper records get lost or are incomplete',
          'Poor or no internet', 'Power cuts', 'Cost to patients (tests or transport)', 'Men come late or not at all',
          'Not enough staff'], other: true },
      { type: 'choice', title: 'How are screening records kept where you work?', required: false,
        choices: ['On paper', 'In SmartCare', 'In another computer system', 'A mix of paper and computer', "I don't know"] },
      { type: 'grid', key: 'work', title: 'How much do you agree? (Your work)', required: false, columns: AGREE,
        rows: [
          'Delays in getting biopsy (pathology) results are a problem for my patients.',
          'Many men are diagnosed with prostate cancer only when it is advanced.',
          'Patients are often lost between screening and diagnosis.',
          'Specialist help is hard to get for my patients.',
        ] },
    ],
  },
  community: {
    title: 'For community members: prostate health',
    items: [
      { type: 'choice', title: 'Before today, had you heard of prostate cancer?', required: true,
        choices: ['Yes', 'No', 'Not sure'] },
      { type: 'choice', title: 'Have you, or a man in your family, ever had a PSA blood test for the prostate?', required: false,
        choices: ['Yes', 'No', "I don't know what a PSA test is", 'Prefer not to say'] },
      { type: 'grid', key: 'hbm', title: 'How much do you agree? (Prostate cancer)', required: false, columns: AGREE,
        rows: [
          'Men in my community could get prostate cancer.',
          'Prostate cancer is a serious illness if it is found late.',
          'Finding prostate cancer early makes treatment more likely to work.',
          'Getting checked for prostate cancer is difficult where I live.',
        ] },
      { type: 'checkbox', title: 'What stops men from getting checked for prostate cancer? (Tick all that apply)', required: false,
        choices: ['The clinic is far away', 'The cost of tests or transport', 'Long waits for results',
          'Fear of the examination', 'Fear of bad news', 'Shame or what others will say', 'Not knowing that checks exist',
          'No symptoms so no need', 'Clinic staff are too busy'], other: true },
      { type: 'checkbox', title: 'Where do you usually get health information? (Tick all that apply)', required: false,
        choices: ['Clinic or hospital staff', 'Community health worker', 'Radio', 'Television', 'Church or community meetings',
          'Family or friends', 'WhatsApp or Facebook', 'Searching the internet'], other: true },
    ],
  },
  app: {
    title: 'About the app',
    intro:
      'Please read this short description, then answer the questions.\n\n' +
      'The app is a research version (not yet in use). It would:\n' +
      '• let clinic staff record prostate screening (for example PSA results) on a phone, even without internet, and send it when the connection returns;\n' +
      '• use artificial intelligence (AI) to help clinicians read MRI scans and biopsy slides and estimate the chance of significant cancer, ' +
      'with an explanation of why. The clinician always makes the decision;\n' +
      '• give men an assistant that answers questions about the prostate in simple language, and can read the answers aloud;\n' +
      '• let patients see their own results and messages from their clinic;\n' +
      '• keep the information locked (encrypted), and share it with SmartCare only when the patient agrees.',
    items: [
      { type: 'grid', key: 'tam1', title: 'How much do you agree? (Usefulness and ease of use)', required: false, columns: AGREE,
        rows: [
          'An app like this would help men in Zambia find prostate cancer earlier.',
          'An app like this would shorten the time it takes to get a diagnosis.',
          'An app like this would be useful in my community or workplace.',
          'I expect an app like this would be easy for me to use.',
          'Being able to use the app without internet is important where I live or work.',
        ] },
      { type: 'grid', key: 'tam2', title: 'How much do you agree? (Trust, privacy and use)', required: false, columns: AGREE,
        rows: [
          'I would trust an AI result if a clinician checks it and explains it.',
          'It is important that the app shows why the AI gave its answer.',
          'I would worry about the privacy of health information kept in an app.',
          'If this app were available, I would use it or recommend it.',
          "I would be comfortable asking the app's assistant questions about prostate health.",
          'I would prefer to use the app in a Zambian language such as Bemba or Nyanja.',
        ] },
      { type: 'checkbox', title: 'Which features would be most useful? (Choose up to 3)', required: false, max: 3,
        choices: ['Recording screening without internet', 'AI help with MRI scans and biopsy slides',
          'An explanation of each AI result', 'An assistant that answers questions', 'Reading answers aloud',
          'Results and reminders on the phone', 'The app in Zambian languages', 'Sharing records with SmartCare',
          'Faster biopsy and pathology results'] },
      { type: 'scale', title: 'Overall, how useful would this app be?', required: true, low: 'Not useful at all',
        high: 'Extremely useful' },
    ],
  },
  ideas: {
    title: 'Your ideas',
    items: [
      { type: 'paragraph', title: 'What would stop you from using an app like this?', required: false },
      { type: 'paragraph', title: 'What else should the app do?', required: false },
      { type: 'paragraph', title: 'Any other comments?', required: false },
    ],
  },
  thanks:
    'Thank you for taking part. Your answers will help design a better tool for prostate cancer screening in Zambia. ' +
    'If you have any concern about your health, please speak to a clinician.',
};

/** What each statement measures, for the summary (it is never shown to participants). */
const CONSTRUCTS = {
  'Men in my community could get prostate cancer.': 'HBM: perceived susceptibility',
  'Prostate cancer is a serious illness if it is found late.': 'HBM: perceived severity',
  'Finding prostate cancer early makes treatment more likely to work.': 'HBM: perceived benefits',
  'Getting checked for prostate cancer is difficult where I live.': 'HBM: perceived barriers',
  'An app like this would help men in Zambia find prostate cancer earlier.': 'TAM: perceived usefulness',
  'An app like this would shorten the time it takes to get a diagnosis.': 'TAM: perceived usefulness',
  'An app like this would be useful in my community or workplace.': 'TAM: perceived usefulness',
  'I expect an app like this would be easy for me to use.': 'TAM: perceived ease of use',
  'Being able to use the app without internet is important where I live or work.': 'Context: offline need',
  'I would trust an AI result if a clinician checks it and explains it.': 'Trust in AI',
  'It is important that the app shows why the AI gave its answer.': 'Explainability',
  'I would worry about the privacy of health information kept in an app.': 'Privacy concern (higher = more worried)',
  'If this app were available, I would use it or recommend it.': 'TAM: intention to use',
  "I would be comfortable asking the app's assistant questions about prostate health.": 'TAM: intention to use',
  'I would prefer to use the app in a Zambian language such as Bemba or Nyanja.': 'Language preference',
};

/** Statements whose answers are combined into one score, with Cronbach's alpha. */
const SCALES = {
  'Perceived usefulness (3 statements)': [
    'An app like this would help men in Zambia find prostate cancer earlier.',
    'An app like this would shorten the time it takes to get a diagnosis.',
    'An app like this would be useful in my community or workplace.',
  ],
  'Acceptance: usefulness, ease of use and intention (6 statements)': [
    'An app like this would help men in Zambia find prostate cancer earlier.',
    'An app like this would shorten the time it takes to get a diagnosis.',
    'An app like this would be useful in my community or workplace.',
    'I expect an app like this would be easy for me to use.',
    'If this app were available, I would use it or recommend it.',
    "I would be comfortable asking the app's assistant questions about prostate health.",
  ],
};

// ---------------------------------------------------------------------------
// 3. Building the form
// ---------------------------------------------------------------------------
function createSurvey() {
  if (RESEARCHER.indexOf('[') === 0 || CONTACT.indexOf('[') === 0) {
    throw new Error('Fill in RESEARCHER, SUPERVISOR, CONTACT and ETHICS at the top of the script first.');
  }
  const form = FormApp.create(SURVEY.title);
  form.setDescription(SURVEY.description);
  form.setCollectEmail(false);
  form.setLimitOneResponsePerUser(false); // people without a Google account can answer
  form.setAllowResponseEdits(false);
  form.setShowLinkToRespondAgain(false);
  form.setProgressBar(true);
  form.setConfirmationMessage(SURVEY.thanks);

  // Page 1: information and consent.
  form.addSectionHeaderItem().setTitle(SURVEY.consent.title).setHelpText(SURVEY.consent.text);
  const consent = form.addMultipleChoiceItem().setTitle(SURVEY.consent.question).setRequired(true);

  // Page 2: about you (the role question decides the next page).
  form.addPageBreakItem().setTitle(SURVEY.about.title);
  let roleItem = null;
  SURVEY.about.items.forEach(function (q) {
    if (q.type === 'role') {
      roleItem = form.addMultipleChoiceItem().setTitle(q.title).setRequired(true);
    } else {
      addItem(form, q);
    }
  });

  // Page 3: health workers; page 4: community members; page 5: the app; page 6: ideas.
  const workerPage = form.addPageBreakItem().setTitle(SURVEY.healthWorker.title);
  SURVEY.healthWorker.items.forEach(function (q) { addItem(form, q); });
  const communityPage = form.addPageBreakItem().setTitle(SURVEY.community.title);
  SURVEY.community.items.forEach(function (q) { addItem(form, q); });
  const appPage = form.addPageBreakItem().setTitle(SURVEY.app.title).setHelpText(SURVEY.app.intro);
  SURVEY.app.items.forEach(function (q) { addItem(form, q); });
  form.addPageBreakItem().setTitle(SURVEY.ideas.title);
  SURVEY.ideas.items.forEach(function (q) { addItem(form, q); });

  // Branching: "No" to consent ends the form; health workers skip the community page.
  consent.setChoices([
    consent.createChoice(SURVEY.consent.yes, FormApp.PageNavigationType.CONTINUE),
    consent.createChoice(SURVEY.consent.no, FormApp.PageNavigationType.SUBMIT),
  ]);
  const role = SURVEY.about.items.filter(function (q) { return q.type === 'role'; })[0];
  roleItem.setChoices([
    roleItem.createChoice(role.health, workerPage),
    roleItem.createChoice(role.community, communityPage),
  ]);
  communityPage.setGoToPage(appPage); // reached only after the health-worker page

  // Answers go to a new Google Sheet.
  const sheet = SpreadsheetApp.create(SURVEY.title + ' (responses)');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, sheet.getId());
  PropertiesService.getScriptProperties().setProperty('SHEET_ID', sheet.getId());

  Logger.log('Send this link to participants: ' + form.getPublishedUrl());
  Logger.log('Edit the form here: ' + form.getEditUrl());
  Logger.log('Answers are saved here: ' + sheet.getUrl());
}

function addItem(form, q) {
  let item;
  if (q.type === 'choice') {
    item = form.addMultipleChoiceItem().setChoiceValues(q.choices);
    if (q.other) item.showOtherOption(true);
  } else if (q.type === 'dropdown') {
    item = form.addListItem().setChoiceValues(q.choices);
  } else if (q.type === 'checkbox') {
    item = form.addCheckboxItem().setChoiceValues(q.choices);
    if (q.other) item.showOtherOption(true);
    if (q.max) {
      item.setValidation(FormApp.createCheckboxValidation()
        .setHelpText('Please choose up to ' + q.max + '.')
        .requireSelectAtMost(q.max)
        .build());
    }
  } else if (q.type === 'grid') {
    item = form.addGridItem().setRows(q.rows).setColumns(q.columns);
  } else if (q.type === 'scale') {
    item = form.addScaleItem().setBounds(1, 5).setLabels(q.low, q.high);
  } else if (q.type === 'paragraph') {
    item = form.addParagraphTextItem();
  } else {
    throw new Error('Unknown question type: ' + q.type);
  }
  item.setTitle(q.title).setRequired(!!q.required);
  return item;
}

// ---------------------------------------------------------------------------
// 4. Analysis: a "Summary" tab in the response sheet
// ---------------------------------------------------------------------------
function summariseResponses() {
  const id = PropertiesService.getScriptProperties().getProperty('SHEET_ID');
  if (!id) throw new Error('Run createSurvey first (it remembers the response sheet).');
  const book = SpreadsheetApp.openById(id);
  const responses = book.getSheets().filter(function (s) {
    return s.getLastRow() > 0 && String(s.getRange(1, 1).getValue()).toLowerCase() === 'timestamp';
  })[0];
  if (!responses || responses.getLastRow() < 2) throw new Error('There are no answers yet.');
  const values = responses.getDataRange().getValues();
  const rows = summarise(values[0].map(String), values.slice(1));
  let out = book.getSheetByName('Summary');
  if (out) out.clear(); else out = book.insertSheet('Summary');
  const width = rows.reduce(function (w, r) { return Math.max(w, r.length); }, 1);
  out.getRange(1, 1, rows.length, width).setValues(rows.map(function (r) {
    return r.concat(new Array(width - r.length).fill(''));
  }));
  out.autoResizeColumns(1, width);
}

/**
 * The summary as rows of cells. Pure (no Google services), so it can be checked
 * on any computer: headers are the sheet's first row, answers the other rows.
 */
function summarise(headers, answers) {
  const col = function (title) { return headers.indexOf(title); };
  const consentCol = col(SURVEY.consent.question);
  const consented = answers.filter(function (r) { return r[consentCol] === SURVEY.consent.yes; });
  const role = SURVEY.about.items.filter(function (q) { return q.type === 'role'; })[0];
  const roleCol = col(role.title);
  const groups = [
    ['All', consented],
    ['Health workers', consented.filter(function (r) { return r[roleCol] === role.health; })],
    ['Community members', consented.filter(function (r) { return r[roleCol] === role.community; })],
  ];
  const modeCol = col(SURVEY.about.items[0].title);
  const interviews = consented.filter(function (r) { return String(r[modeCol]).indexOf('interview') >= 0; }).length;

  const out = [];
  out.push(['Survey summary', 'made ' + new Date().toISOString().slice(0, 10)]);
  out.push(['Answers received', answers.length]);
  out.push(['Agreed to take part (counted below)', consented.length]);
  out.push(['Health workers', groups[1][1].length, 'Community members', groups[2][1].length]);
  out.push(['Filled in by the researcher during an interview', interviews]);
  out.push([]);

  // Agreement statements: 1 = strongly disagree ... 5 = strongly agree.
  out.push(['AGREEMENT STATEMENTS (1 = strongly disagree, 5 = strongly agree)']);
  out.push(['Statement', 'Measures', 'Answers', 'Mean', 'SD', '% agree (4-5)', '% disagree (1-2)',
    'Mean, health workers', 'Mean, community members']);
  const grids = allQuestions().filter(function (q) { return q.type === 'grid'; });
  grids.forEach(function (g) {
    g.rows.forEach(function (statement) {
      const c = col(g.title + ' [' + statement + ']');
      if (c < 0) return;
      const all = scores(consented, c);
      out.push([statement, CONSTRUCTS[statement] || '', all.length, round(mean(all)), round(sd(all)),
        pct(all.filter(function (v) { return v >= 4; }).length, all.length),
        pct(all.filter(function (v) { return v <= 2; }).length, all.length),
        round(mean(scores(groups[1][1], c))), round(mean(scores(groups[2][1], c)))]);
    });
  });
  out.push([]);

  // Combined scales with Cronbach's alpha (people who answered every statement).
  out.push(['COMBINED SCALES', 'Statements', 'People (all statements answered)', 'Mean of the scale', 'SD',
    "Cronbach's alpha"]);
  Object.keys(SCALES).forEach(function (name) {
    const cols = SCALES[name].map(function (s) {
      const g = grids.filter(function (q) { return q.rows.indexOf(s) >= 0; })[0];
      return col(g.title + ' [' + s + ']');
    });
    const complete = consented
      .map(function (r) { return cols.map(function (c) { return AGREE.indexOf(r[c]) + 1; }); })
      .filter(function (v) { return v.every(function (x) { return x > 0; }); });
    const totals = complete.map(function (v) { return mean(v); });
    out.push([name, cols.length, complete.length, round(mean(totals)), round(sd(totals)),
      round(cronbach(complete))]);
  });
  out.push(['Alpha of 0.7 or more is usually taken as acceptable; it needs at least about 20 complete answers to mean much.']);
  out.push([]);

  // Overall usefulness (1-5).
  const scale = allQuestions().filter(function (q) { return q.type === 'scale'; })[0];
  const sc = col(scale.title);
  out.push(['OVERALL USEFULNESS (1 to 5)', 'Answers', 'Mean', 'SD', '% 4 or 5']);
  groups.forEach(function (g) {
    const v = g[1].map(function (r) { return Number(r[sc]); }).filter(function (x) { return x >= 1; });
    out.push([g[0], v.length, round(mean(v)), round(sd(v)), pct(v.filter(function (x) { return x >= 4; }).length, v.length)]);
  });
  out.push([]);

  // Choice and tick-box questions: how many people chose each option.
  out.push(['CHOICES', 'Option', 'People', '% of those who answered']);
  allQuestions().forEach(function (q) {
    if (['choice', 'dropdown', 'checkbox'].indexOf(q.type) < 0) return;
    const c = col(q.title);
    if (c < 0) return;
    const answered = consented.filter(function (r) { return String(r[c]).trim() !== ''; });
    const counts = {};
    q.choices.forEach(function (ch) { counts[ch] = 0; });
    let other = 0;
    answered.forEach(function (r) {
      const picked = q.type === 'checkbox' ? splitTicks(String(r[c]), q.choices) : { known: [String(r[c])], other: false };
      picked.known.forEach(function (ch) { if (ch in counts) counts[ch] += 1; else other += 1; });
      if (picked.other) other += 1;
    });
    out.push([q.title, '', answered.length + ' answered']);
    q.choices.forEach(function (ch) { out.push(['', ch, counts[ch], pct(counts[ch], answered.length)]); });
    if (q.other || other > 0) out.push(['', 'Other (written in)', other, pct(other, answered.length)]);
  });
  out.push([]);
  out.push(['Written answers are in the response tab; read them all and group them into themes for the report.']);
  return out;
}

function allQuestions() {
  return [].concat(SURVEY.about.items, SURVEY.healthWorker.items, SURVEY.community.items, SURVEY.app.items,
    SURVEY.ideas.items);
}

/** Tick-box answers are saved as "A, B, C"; options never contain ", ". */
function splitTicks(text, choices) {
  const parts = text.split(', ').filter(function (p) { return p !== ''; });
  return {
    known: parts.filter(function (p) { return choices.indexOf(p) >= 0; }),
    other: parts.some(function (p) { return choices.indexOf(p) < 0; }),
  };
}

function scores(rows, c) {
  return rows.map(function (r) { return AGREE.indexOf(r[c]) + 1; }).filter(function (v) { return v > 0; });
}
function mean(v) { return v.length ? v.reduce(function (a, b) { return a + b; }, 0) / v.length : null; }
function sd(v) {
  if (v.length < 2) return null;
  const m = mean(v);
  return Math.sqrt(v.reduce(function (a, x) { return a + (x - m) * (x - m); }, 0) / (v.length - 1));
}
function variance(v) { const s = sd(v); return s === null ? null : s * s; }
/** Cronbach's alpha of people x statements: k/(k-1) x (1 - sum of item variances / variance of totals). */
function cronbach(matrix) {
  if (matrix.length < 2) return null;
  const k = matrix[0].length;
  const items = [];
  for (let j = 0; j < k; j++) items.push(variance(matrix.map(function (r) { return r[j]; })));
  const total = variance(matrix.map(function (r) { return r.reduce(function (a, b) { return a + b; }, 0); }));
  if (!total) return null;
  return (k / (k - 1)) * (1 - items.reduce(function (a, b) { return a + b; }, 0) / total);
}
function round(x) { return x === null ? '' : Math.round(x * 100) / 100; }
function pct(n, d) { return d ? Math.round((1000 * n) / d) / 10 + '%' : ''; }
