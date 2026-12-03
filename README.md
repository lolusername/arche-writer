# arche-writer

Pangram labeled both test passages **AI**. After a local model rewrote the database passage, Pangram marked the whole rewrite **Human**. The philosophy essay shows why the starting point matters. A local rewrite of an earlier Codex-edited draft reached **96.83% Human**. Pangram also labeled the original **AI** after the app removed its Markdown. [See the plain text and test results](docs/rewrite-quality.md#what-happened-when-the-formatting-was-removed)

arche-writer lets you try the same experiment. **Hemmingway** rewrites your passage. **Pangram** reads each version and labels it **Human**, **Mixed**, or **AI**. You can open the exact text Pangram checked and compare it with your original.

[Download the app](#download-the-app) · [Try your first check](#your-first-pangram-run) · [How it works](docs/methodology.md)

## Two test passages

Both originals were supplied as output from Astra 6.2. You can open the files below without installing anything. To check your own writing, you’ll need a Pangram account with credit.

| Passage | Original | Fresh automatic rewrite |
| --- | --- | --- |
| SQL and NoSQL databases | [Read the original · AI](examples/sql-and-nosql-original.txt) | [Read the rewrite · Human](examples/retest/0.1.9/sql-2.txt) |
| Secularism, science and philosophy | [Read the original · AI](examples/secularism-and-science-original.txt) | [Read the rewrite · Mixed](examples/retest/local-editorial/automatic-01.txt) |

**One thing to look for in the database example.** Both versions describe a university keeping track of students and courses. The rewrite adds that most other databases leave validation to the application. The original makes a more limited claim. Pangram marked every part Human, including the added claim.

**In the philosophy example**, the automatic rewrite keeps the original question about whether society should maximize competition just because it is common. Pangram marked 28.8% of that draft Human. A later local edit used Pangram’s feedback to bring that share to **46.5%**. The label stayed Mixed. These runs used the earlier text format.

One sentence about the scientific method stayed exactly the same in both drafts. Pangram first marked it Human, then included it in a longer passage marked AI. [See the sentence and all seven scores](docs/rewrite-quality.md#the-secularism-essay)

In an earlier experiment, Codex helped edit the drafts before scanning. Both of those rewrites received Human. The philosophy example opens with surveillance cameras and asks, “Did the cameras bring crime down?” [See the two edits that took the philosophy essay from 87.48% to 92.64%](docs/secularism-editorial-comparison.md) · [Earlier database rewrite](examples/sql-and-nosql-rewrite.txt) · [All results and costs](docs/rewrite-quality.md)

## Download the app

Choose your computer to download version 0.1.11.

- **Mac** with an M-series chip and macOS **26.2 or later**. Open the download, drag **arche-writer** into **Applications**, then open it there. [Download for Mac](https://github.com/lolusername/arche-writer/releases/download/v0.1.11/arche-writer-0.1.11-mac-arm64.dmg)
- **Windows 10 or later** on a 64-bit Intel or AMD PC. Right-click the download, choose **Extract All**, then double-click **Open arche-writer.cmd**. Leave its window open while you work. [Download for Windows](https://github.com/lolusername/arche-writer/releases/download/v0.1.11/arche-writer-0.1.11-windows-x64.zip)
- **Chromebook or Debian Linux.** Enable Linux first on a Chromebook. Choose the download for your processor, open it, select **Install**, then open **arche-writer** from your apps. [Intel or AMD](https://github.com/lolusername/arche-writer/releases/download/v0.1.11/arche-writer-0.1.11-Linux-amd64.deb) · [64-bit ARM](https://github.com/lolusername/arche-writer/releases/download/v0.1.11/arche-writer-0.1.11-Linux-arm64.deb)

<details>
<summary>Help choosing or opening a download</summary>

- **Which Mac?** Open ** → About This Mac** to find your chip and macOS version.
- **Mac cannot verify the developer?** This release has no Apple notarization. If you trust the download, try opening it once, then look for **Open Anyway** in **System Settings → Privacy & Security**. Stop if the alert says the app is damaged or will damage your computer. [Apple’s guide to app alerts](https://support.apple.com/en-us/102445)
- **Which Chromebook download?** Check your processor in **Diagnostics**. MediaTek and Qualcomm use ARM. A school or work device may need administrator approval. [Chromebook Linux setup](https://support.google.com/chromebook/answer/9145439)
- **GitHub says “404”?** While this project is private, sign in with the invited account and accept the invitation.
- **Several devices?** Extract the sharing kit, then open **Start here.html**. [Get the sharing kit for version 0.1.11](https://github.com/lolusername/arche-writer/releases/download/v0.1.11/arche-writer-0.1.11-Sharing-Kit.zip) · [All release downloads](https://github.com/lolusername/arche-writer/releases/latest)

</details>

## Your first Pangram run

**You’ll need your Pangram API key**, a private code that lets the app charge checks to your Pangram account. One **scan** means Pangram reads one version. You approve the cost first. [Get your Pangram key](https://www.pangram.com/apikey)

The first three pictures use a practice passage. The Results picture comes from a paid scan of the database rewrite.

### 1. Add a passage and connect Pangram

1. Paste a passage under **Add text** or choose **Upload a file**. If you paste Markdown such as `**the library**`, the writer and Pangram receive “the library.”
2. Leave **Rewrite until Human** selected. For just one check of your original, choose **Change action → Check**.
3. Under **Connect Pangram**, paste your key and click **Connect key**. Connecting the account is free.

![Connect Pangram has a link to get a key, a space to paste it, and a Connect key button.](docs/images/connect-pangram.png)

### 2. Choose a writer if you want rewrites

Skip to step 3 if you chose **Check** or your writer is ready.

- **Online.** Click **Use Hemmingway online**, paste your Hemmingway key, and click **Connect Hemmingway**. Hemmingway charges for writing and for checking the draft against your source. [Get a Hemmingway key](https://hemmingway.io/platform/#keys)
- **On a supported Mac.** Open **Download for this Mac**, read and accept the noncommercial license, then click **Download local model** (about 15 GB). Once downloaded, the writer runs on your Mac without a fee for each rewrite. Pangram still charges for scans.

![Set up rewriting offers an online writer and, on a supported Mac, a 15.2 GB download to write on the computer.](docs/images/connect-writer.png)

### 3. Review the cost and start

Under **Scan budget**, enter your limit for Pangram checks. It starts at **$2**. Click **Review cost**.

In the picture, the app estimates **55¢** to check the original and up to five rewrites. It adds a small allowance to each scan, so the button says **Approve up to $0.61**. Click that button to start. If the first version gets a Human label, the app can stop after one check.

![The cost preview for a 37-word passage estimates $0.55 and offers an Approve up to $0.61 button.](docs/images/approve-scan.png)

### 4. Read the result and keep the version you want

If the original gets **Human**, the app stops. Otherwise, it can rewrite, check whether the meaning changed, and ask Pangram to read the draft. It may reach your limit with **Mixed** or **AI** as its best result.

In **Results**, the percentage tells you how much of the passage Pangram marked Human. Read the draft to decide whether its facts, emphasis, and argument survived. The writer can add a convincing detail of its own even after the app checks the draft.

![The actual database result. Pangram 4.1 marked all 574 words in Rewrite 2 Human. Download Word and Compare with original are below the result.](docs/images/sql-pangram-result.png)

- **Compare with original** shows changes from the version the writer revised. That can be an earlier rewrite.
- **Download Word** saves the version shown. Reopen your work later under **Saved documents**.

[Read the methodology — what “best” means, what the app checks, and what a scan costs](docs/methodology.md)

## Other questions

<details>
<summary>What if the rewrite changes my meaning?</summary>

Open **Versions & export** and choose the draft under **Saved source version**. Read it alongside the original. To correct it, change the wording in the editor and click **Save version**. To see what Pangram says about your correction, choose **Change action → Check** and review the cost. The earlier score stays attached to the text Pangram read.

</details>

<details>
<summary>How do I try one of the test passages or upload my own file?</summary>

Open an original in the [two test passages](#two-test-passages). On GitHub, click **Download raw file** to save the text. In the app, choose **Upload a file**.

You can upload Word (.docx), plain text, Markdown, or a PDF with text you can select. A PDF made of scanned images needs text recognition first. The app reads files up to 20 MB, with up to 300,000 characters of text. PDFs can have up to 500 pages. For rewrites, choose a passage of up to 6,000 words at a time.

For a link labeled “library hours,” Pangram reads “library hours.” A web address written out in the sentence stays visible. **Text** exports the exact words of a saved version. **Download original** retrieves your uploaded file, including its original links and formatting.

</details>

<details>
<summary>How do I change the number of attempts or get just one rewrite?</summary>

In **More options**, you can change the usual five rewrite attempts or skip checking the original. The app stops when it gets a Human label, reaches a limit, or cannot continue. You can still read a draft that failed the app’s checks. If you skipped the original and every rewrite was blocked, you finish without a Pangram score.

For one rewrite, choose **Change action → Rewrite**. Only the writer gets the text. It checks the draft against the starting passage. Online writing and review fees still apply.

</details>

<details>
<summary>Who sees my writing, and who charges me?</summary>

- **Pangram** receives the whole version being checked. At the rate the app uses for Pangram 4, it estimates 5¢ for every 100 words, rounding the word count up to the next hundred when needed. A 1,000-word scan has a 50¢ estimate. The app may reuse a previous result for exactly the same text and detector setting. If you cancel after a scan has been sent, Pangram may still charge for it.
- **Hemmingway** receives the text it rewrites when you use the online writer. It can also charge for checking whether each draft kept your meaning. The cost preview shows the maximum number of these checks per attempt. If you select the downloaded local writer on a Mac, that work happens on your computer.
- **OpenAI or Anthropic** can review a saved result if you choose **Review facts and recheck**. The reviewer receives the original and the draft. Its account can charge for up to two requests. If it makes a correction that passes review, the changed version needs its own Pangram result. Its label can change.

The app saves documents and versions on this computer. The browser edition keeps keys in memory until you stop the local service or clear the keys. The Mac app can remember your Pangram and writer keys using encrypted storage. Keys for the optional factual review last for the service session.

</details>

<details>
<summary>How do I get my original file back or export an older version?</summary>

Under **Versions & export**, choose **Download original** to recover the exact file you uploaded. For a particular draft, choose it under **Saved source version**, then choose **Word**, **Markdown**, or **Text** under **Export working version**. An export builds a new file from the saved text. Check images, links, and layout against your original if they matter.

</details>

<details>
<summary>Where can I find the test records and instructions for developers?</summary>

The Mac app uses Electron. All editions share a Vue editor, a local FastAPI service, and SQLite for document history. The test records cover the two real passages, the separate automatic database run, and drafts blocked before a scan. The success rate on new passages is still unknown.

[Validation and limits](docs/validation.md) · [Build or run from source](docs/development.md) · [Desktop packaging](desktop/README.md) · [API contract](docs/api-contract.md) · [Provider research](docs/provider-research.md) · [Commercial licensing notes](docs/commercial-plan.md) · [Third-party frontend notices](THIRD-PARTY-NOTICES.txt)

</details>
