# User guide

DocQuorum reads PDF documents for you. Open it at http://localhost:8501. Each screen has an example file, so you can try it without a document of your own.

## Extract: get data out of a document

1. Choose **Invoice** or **Application form**.
2. Upload a PDF, a scan or a photo, or tick the example file.
3. Keep **Quick**, or choose **Thorough** to compare three agents. In our tests both were equally accurate, but Thorough can take a few minutes per document.
4. Press **Extract data**. The first run takes longer because the model has to load.

You get a short summary and a table of values. The table is checked against the document, the summary is not, so rely on the table. Three things deserve attention:

- **Yellow boxes** report problems in the document itself, such as a total that does not add up.
- **Please check** lists the values the system is least sure about. Compare them with the document.
- **"not in the document"** means that no value was found.

Open **What each agent answered** to see the evidence for each value and, in Thorough mode, where the agents disagreed. *How to combine the agents* applies to Thorough mode only and can stay on its default setting.

## Review: check and approve

Documents with uncertain values or other problems wait here. Open the text of the document, compare it with the fields, correct what is wrong and press **Approve**. Fields marked *please check* are the uncertain ones. The app remembers what you changed; the list is at the bottom of the Reports tab.

## Ask: question your documents

1. Upload a PDF and press **Add to the library**.
2. Type a question in Turkish or English and press **Ask**.

Below the answer are the passages it came from, with page numbers. If the documents do not contain the answer, the app says so.

## Study: make a quiz from lecture notes

1. Upload your notes and choose the number of questions.
2. Press **Create quiz**, answer, then press **Check answers**.

Every solution shows the sentence and page it is based on. For long notes, the quiz uses pages spread across the document.

## Reports

All processed documents are collected here: monthly totals, upcoming payments and full lists. To download a table, move the pointer over it and use the download button. Processing the same document again replaces the earlier result.

## If something goes wrong

| Message | What to do |
|---|---|
| Is Ollama running? | Start Ollama and try again. |
| needs Tesseract | The file is a scan or photo. Install text recognition as described in the README. |
| No text could be read | The picture is too blurred or empty. Try a sharper one. |
| password protected | Save a copy without a password. |
| model stopped working | The result is usable, but check the values the agents disagree on. |
| too long | Split the PDF into shorter files. |

The models can make mistakes. Check important values against the document before you rely on them.
