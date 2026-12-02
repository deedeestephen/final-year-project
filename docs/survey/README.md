# Needs and acceptance survey (Google Form)

This survey asks health workers and community members in Zambia whether an app like PCa mHealth would be useful, what stops men from being checked, and which features matter most. It is separate from the hands-on usability test in [../uat/](../uat/README.md), which happens after people have used the app.

| File | What it is |
|---|---|
| [create-survey-form.gs](create-survey-form.gs) | A Google Apps Script that builds the whole Google Form in your Google account, with its response sheet and an automatic summary |
| [questionnaire.md](questionnaire.md) | The same questions as a printable questionnaire, for the report appendix, the ethics application and paper or interview use. It is generated from the script, so the two always match |

## What it measures

The questions follow the two frameworks in the research proposal (section 2):

- **Technology Acceptance Model** (Davis, 1989): perceived usefulness (3 statements), perceived ease of use, and intention to use (2 statements). The summary combines them into two scales and gives Cronbach's alpha.
- **Health Belief Model** (Becker, 1974): perceived susceptibility, severity, benefits and barriers (community members), plus a list of barriers to choose from.

It also asks about trust in AI, the need for explanations, privacy, offline use, languages, and, for health workers, the delays and problems the proposal describes (for example the time from screening to diagnosis).

The form has six pages. "No" to consent ends it. Health workers and community members each get their own page, then everyone answers the same questions about the app. It takes about 10 minutes. It asks for **no name, phone number, NRC number or e-mail address**.

## 1. Before you send it

1. **Ethics.** Ask your supervisor whether this survey needs approval from the ZCAS University ethics committee (and the National Health Research Authority if you survey health workers in facilities). Put the reference in the script. Do not collect answers before the approval you need.
2. Open `create-survey-form.gs` and fill in the four lines at the top: your name, your supervisor, your contact (phone or university e-mail), and the ethics reference.

## 2. Make the form (about 5 minutes)

1. Sign in to your Google account and open **https://script.google.com**.
2. Click **New project**. Delete the few lines already there.
3. Copy everything in `create-survey-form.gs` and paste it in. Click the **Save** icon and name the project, for example *PCa survey*.
4. In the bar at the top, choose **createSurvey** and click **Run**.
5. Google asks for permission: click **Review permissions**, choose your account, then **Advanced**, then **Go to PCa survey (unsafe)**, then **Allow**. (It says "unsafe" only because you wrote the script yourself and Google has not reviewed it.)
6. When it finishes, the **Execution log** at the bottom shows three links:
   - **Send this link to participants:** the form people fill in.
   - **Edit the form here:** to check it or change wording.
   - **Answers are saved here:** the Google Sheet that collects every answer.
7. Open the participant link yourself and fill it in once as a test (answer "No" to consent so the test is not counted, or delete your test row from the sheet afterwards).

The form also appears in your Google Drive and at forms.google.com.

## 3. Collect answers

- **Online:** share the participant link by WhatsApp, e-mail or a QR code (in the form editor: **Send**, then the link icon; any QR code maker can turn the link into a code to print).
- **Interviews:** read each question aloud, exactly as written, and enter the person's answers in the form yourself on your phone, choosing *"By the researcher, who asked me the questions (interview)"* in question 2. Read the consent text to them first and only continue if they agree. Then every interview is saved, dated, in the same sheet, and the summary counts how many answers came from interviews.
- **On paper:** print [questionnaire.md](questionnaire.md) (open it in VS Code or GitHub and print, or paste it into Word). Type each paper form into the online form later, with question 2 answered the way it was filled in. Keep the paper forms locked away.

**Who to ask:** a mix of health workers (clinical officers, nurses, doctors, laboratory staff) and community members, especially men over 40 and their families, from urban and rural areas. Aim for at least 30 people in each group if you can, so the percentages and Cronbach's alpha mean something.

## 4. Analyse the answers

**Google's own charts:** in the form editor, open the **Responses** tab, then **Summary**. Each question has a chart; you can copy charts into your report.

**The summary tab:** in the Apps Script project, choose **summariseResponses** and click **Run**. A **Summary** tab appears in the response sheet, and is rebuilt each time you run it. It contains:

- the number of answers: in all, who agreed, health workers and community members, and how many were interviews;
- for each agreement statement: the number of answers, the mean (1 = strongly disagree, 5 = strongly agree), the standard deviation, the percentage who agree (4 or 5) and who disagree (1 or 2), and the mean for each group;
- the combined **perceived usefulness** and **acceptance** scales, with **Cronbach's alpha** (0.7 or more is usually acceptable);
- overall usefulness (1 to 5) for everyone and for each group;
- for every choice and tick-box question, how many people chose each option, including "Other".

Only people who agreed to take part are counted. Written answers stay in the response tab: read them all, group them into themes (for example *cost*, *trust*, *language*), and quote short examples without anything that could identify the person.

**In the report:**

- Describe who answered: role, age group, province, and urban or rural.
- Report the acceptance scales with their alpha, and the share who agree for each statement.
- Compare health workers with community members.
- Say what the open answers add.
- State the limits: who you could reach, how many answered, and that the survey describes an app people had not yet used.

## 5. Keep it safe and honest

- Keep the response sheet private (only you and your supervisor). Do not share the edit link.
- Never add, change or delete answers to improve the results; remove only your own test answers, and say so.
- Delete the responses when the study ends, as the consent text and your ethics approval say.
- If someone describes a health problem, do not give advice: tell them to see a clinician.
