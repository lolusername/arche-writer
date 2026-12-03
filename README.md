# Text rewrite

Text rewrite helps you revise a document and see how Pangram, an AI-text detector, labels each draft. You can keep your original, compare versions, and download the one you want as a Word file. The app runs on your computer. You can try the editor for free without a paid account or any coding.

## Download the app

**[Download Text rewrite for Mac](https://github.com/lolusername/prose-lab/releases/download/v0.1.5/Text-Rewrite-0.1.5-mac-arm64.dmg)** · **[Download for Windows](https://github.com/lolusername/prose-lab/releases/download/v0.1.5/Text-Rewrite-0.1.5-windows-x64.zip)**

Choose the file for your computer. Installation uses Finder on Mac or the file manager on Windows, Linux, and Chromebook.

| Your computer | How to install version 0.1.5 |
| --- | --- |
| **Mac with an Apple chip** | In ** → About This Mac**, look for an M-series chip and macOS **26.2 or later**. Open the downloaded **.dmg**, drag **Text rewrite** onto **Applications**, then open it from Applications. |
| **Windows with an Intel or AMD processor (64-bit)** | Right-click the downloaded ZIP and choose **Extract All**. Open the extracted folder and double-click **Open Text Rewrite.cmd**. Your browser opens the app. Leave the launcher window open while you work. |
| **Chromebook or Debian Linux** | Download the [Intel/AMD package](https://github.com/lolusername/prose-lab/releases/download/v0.1.5/Text-Rewrite-0.1.5-Linux-amd64.deb) or [ARM package](https://github.com/lolusername/prose-lab/releases/download/v0.1.5/Text-Rewrite-0.1.5-Linux-arm64.deb). On a Chromebook, **Diagnostics** shows your processor. MediaTek and Qualcomm use ARM. Open the downloaded file, choose **Install**, then open **Text rewrite** from your apps. Chromebooks need the [Linux environment](https://support.google.com/chromebook/answer/9145439) enabled. |

**Mac security alerts.** Apple has not notarized this release, so your Mac may ask for an extra step the first time you open it. If you trust this download and macOS says it cannot verify the developer, try opening the app once, then go to **System Settings → Privacy & Security → Open Anyway**. If the alert says the app is damaged or will damage your computer, stop there. [Apple’s guide to these alerts](https://support.apple.com/en-us/102445)

**Trouble downloading?** While this repository is private, GitHub downloads are available to people with repository access. If you see “404”, sign in with the invited account and accept the invitation. You can find every installer on the [latest release page](https://github.com/lolusername/prose-lab/releases/latest).

**Installing on several devices?** The [all-in-one sharing kit](https://github.com/lolusername/prose-lab/releases/download/v0.1.5/Text-Rewrite-0.1.5-Sharing-Kit.zip) includes the four platform packages and a step-by-step device guide. Extract it and open **Start here.html**.

## Try it for free

Once the **Rewrite and check** window opens, try saving and exporting a short note. This exercise works without an API key or a model download.

1. Under **Add text**, paste this sample.

   > The library opens at nine on Friday. Please return the projector to the front desk.

2. Open **Document title**, enter **Library note**, and click **Save version**.
3. Click **New text**, then **Saved documents**. Choose **Library note** to see your saved text again.
4. Open **Versions & export**. Under **Export working version**, choose **Word (.docx)**. Your computer downloads a Word document containing the note.

![Text rewrite editor showing where to paste a note, give it a title, and save a version](docs/images/first-document.png)

You can also choose **Upload a file** to work on an existing Word document (.docx), plain text, Markdown, or a PDF with selectable text. Text rewrite keeps the original file. Scanned PDFs need text recognition first. A Word export creates a new document, so check the formatting if the original has images or a complex layout.

## Rewrite or check your own text

An **API key** is a private code from a service that lets the app use your account. Which keys you need depends on what you want to do.

| What you want | What to choose | What you need |
| --- | --- | --- |
| See how Pangram labels one version | **Change action → Check** | A Pangram key |
| Get one new draft | **Change action → Rewrite** | A writer. Choose Hemmingway online or the on-device writer on a supported Mac. |
| Rewrite and check until Pangram labels a version Human or a limit is reached | **Rewrite until Human** (selected when you open the app) | A Pangram key and a writer |

### Your first automatic rewrite

1. Paste or upload your text. Under **Connect Pangram**, choose **Get a Pangram API key**. Paste your key into the app and click **Connect key**. Connecting checks your account without sending your document. [Pangram key page](https://www.pangram.com/apikey)
2. If the app asks for a writer, **Use Hemmingway online** works on all supported devices. Enter your Hemmingway key and click **Connect Hemmingway**. On a supported Mac, **Download for this Mac** also lets you run the writer on your computer. The separate model download is about **15 GB** and asks you to accept its noncommercial license. [Hemmingway key page](https://hemmingway.io/platform/#keys)
3. Under **Scan budget**, enter your maximum and click **Review cost**. The default is **$2**. Read the estimate, then click **Approve up to** the displayed amount to start. This budget covers Pangram scans. An online writer bills your account separately.
4. Open **Results** to see the strongest scored version and why the run stopped. Choose **Compare with original** to inspect changes or **Download Word** to keep that version. **Saved documents** brings you back later.

Pangram checks the original first by default. If it already receives a Human label, the app stops there. Otherwise it can try up to five rewrites, subject to your budget. A Human label reports how Pangram classified that exact text. Read the result for accuracy before using it, especially names, numbers, and claims.

## Where your text goes

- **Save and export** keep your work on this computer. The editor preserves earlier versions. To export a particular edit after reopening a document, select it under **Versions & export**.
- **Rewrite** uses the writer you chose. The on-device Mac writer processes the draft locally. The online writer receives the text it is asked to revise.
- **Check** sends the selected text to Pangram. An automatic run can send the original and eligible drafts. The app can reuse a saved score for identical text. The preview estimates costs, and the provider determines the actual charge.
- **Review facts and recheck** is optional on a saved result. It sends the original and selected draft to the OpenAI or Anthropic account you connect. That provider can bill up to two review calls. If the text changes and passes verification, Pangram can rescan it. A correction can change the label.

## For developers

The Mac app uses Electron. It shares a Vue editor, local FastAPI service, and SQLite document history with the browser edition. [Run, test, or build from source](docs/development.md) · [Desktop packaging](desktop/README.md) · [API contract](docs/api-contract.md) · [Test results and known limits](docs/validation.md) · [Provider research](docs/provider-research.md) · [Commercial licensing notes](docs/commercial-plan.md) · [Third-party frontend notices](THIRD-PARTY-NOTICES.txt)
