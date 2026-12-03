# arche-writer

**A detector can change its verdict when the words change.** Pangram labeled two Astra 6.2 passages **AI**. After Hemmingway and Codex rewrote them, it labeled both **Human**. A fresh check on December 2 reproduced all four labels.

arche-writer lets you try that experiment with your own writing. **Pangram** is the detector. It reads a passage and labels it **Human**, **Mixed**, or **AI**. **Hemmingway** is the writer. It can try a different wording for Pangram to read. You keep the original and can compare the two.

You can read the examples below without an account. To check your own passage, you’ll need a private code from Pangram (an **API key**) and credit to pay for scans.

[Read the examples](#two-test-passages) · [Download the app](#download-the-app) · [Try your first check](#your-first-pangram-run) · [Read the methodology](docs/methodology.md)

## Two test passages

The philosophy passage ends with an example about surveillance and privacy. The rewrite opens with that same example and asks, “Did the cameras bring crime down?” Read the two openings and see how the argument changes.

| Read the passage | Before | After |
| --- | --- | --- |
| Secularism, science, and philosophy | [Original](examples/secularism-and-science-original.txt) | [Rewrite](examples/secularism-and-science-rewrite.txt) |
| How two kinds of databases work | [Original](examples/sql-and-nosql-original.txt) | [Rewrite](examples/sql-and-nosql-rewrite.txt) |

Both originals were supplied as output from an AI model called Astra 6.2. Hemmingway produced new drafts. Codex, another AI tool, helped choose and edit the versions linked above. An earlier automatic run also reached Human on the database passage. When version 0.1.8 started from the two originals again, its fresh automatic rewrites both scored **AI**. [Original experiment](docs/validation.md#two-passage-study) · [Retest and reading of the philosophy argument](docs/rewrite-quality.md)

## Download the app

Choose your computer to download version 0.1.8.

- **Mac** with an M-series chip and macOS **26.2 or later**. Open the download, drag **arche-writer** into **Applications**, then open it there. [Download for Mac](https://github.com/lolusername/arche-writer/releases/download/v0.1.8/arche-writer-0.1.8-mac-arm64.dmg)
- **Windows** with a 64-bit Intel or AMD chip. Right-click the download, choose **Extract All**, then double-click **Open arche-writer.cmd**. Leave its window open while you work. [Download for Windows](https://github.com/lolusername/arche-writer/releases/download/v0.1.8/arche-writer-0.1.8-windows-x64.zip)
- **Chromebook or Debian Linux.** Enable Linux first on a Chromebook. Choose the download for your processor, open it, select **Install**, then open **arche-writer** from your apps. [Intel or AMD](https://github.com/lolusername/arche-writer/releases/download/v0.1.8/arche-writer-0.1.8-Linux-amd64.deb) · [ARM](https://github.com/lolusername/arche-writer/releases/download/v0.1.8/arche-writer-0.1.8-Linux-arm64.deb)

<details>
<summary>Help choosing or opening a download</summary>

- **Which Mac?** Open ** → About This Mac** to find your chip and macOS version.
- **Mac cannot verify the developer?** This release has no Apple notarization. If you trust the download, try opening it once, then look for **Open Anyway** in **System Settings → Privacy & Security**. Stop if the alert says the app is damaged or will damage your computer. [Apple’s guide to app alerts](https://support.apple.com/en-us/102445)
- **Which Chromebook download?** Check your processor in **Diagnostics**. MediaTek and Qualcomm use ARM. A school or work device may need administrator approval. [Chromebook Linux setup](https://support.google.com/chromebook/answer/9145439)
- **GitHub says “404”?** While this project is private, sign in with the invited account and accept the invitation.
- **Several devices?** Extract the sharing kit, then open **Start here.html**. [Get the sharing kit for version 0.1.8](https://github.com/lolusername/arche-writer/releases/download/v0.1.8/arche-writer-0.1.8-Sharing-Kit.zip) · [All release downloads](https://github.com/lolusername/arche-writer/releases/latest)

</details>

## Your first Pangram run

**You’ll need your Pangram API key**, a private code that lets the app charge checks to your Pangram account. One **scan** means Pangram reads one version. You approve the cost first. [Get your Pangram key](https://www.pangram.com/apikey)

These pictures show the app with sample text and simulated replies.

### 1. Add a passage and connect Pangram

1. In the **arche-writer** window, paste a passage under **Add text** or choose **Upload a file**.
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

![The example result shows Human for Rewrite 1. Beneath the label are Download Word and Compare with original.](docs/images/pangram-result.png)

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

Pangram checks the text the app reads from the file. The app also keeps the file you uploaded.

</details>

<details>
<summary>How do I change the number of attempts or get just one rewrite?</summary>

In **More options**, you can change the usual five rewrite attempts or skip checking the original. The app stops when it gets a Human label, reaches a limit, or cannot continue. You can still read a draft that failed the app’s checks. If you skipped the original and every rewrite was blocked, you finish without a Pangram score.

For one rewrite, choose **Change action → Rewrite**. Only the writer gets the text. It checks the draft against the starting passage. Online writing and review fees still apply.

</details>

<details>
<summary>Who sees my writing, and who charges me?</summary>

- **Pangram** receives the whole version being checked. At the rate the app uses for Pangram 4, it estimates 5¢ for every 100 words, rounding the word count up to the next hundred when needed. A 1,000-word scan has a 50¢ estimate. The app may reuse a previous result for exactly the same text and detector setting. If you cancel after a scan has been sent, Pangram may still charge for it.
- **Hemmingway** receives the text it rewrites when you use the online writer. It can also charge for checking whether each draft kept your meaning. The cost preview shows the maximum number of these checks per attempt. If you use the Mac download, that work happens on your computer.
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
