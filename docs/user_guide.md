# User guide

DocQuorum reads PDF documents for you. Open it at http://localhost:8501. Each screen has an example file, so you can try it without a document of your own.

## Extract: get data out of a document

1. Choose **Invoice** or **Application form**.
2. Upload a PDF or tick the example file.
3. Press **Extract data**. The first run takes longer because the models have to load.

You get a short summary and a table of values. Three things deserve attention:

- **Yellow boxes** report problems in the document itself, such as a total that does not add up.
- **Please check** lists the values the system is least sure about. Compare them with the document.
- **"not in the document"** means that no value was found.

Open **What each agent answered** to see where the agents disagreed and what the evidence was.

*How to combine the agents* can stay on its default setting.

## Ask: question your documents

1. Upload a PDF and press **Add to the library**.
2. Type a question in Turkish or English and press **Ask**.

Below the answer are the passages it came from, with page numbers. If the documents do not contain the answer, the app says so.

## Study: make a quiz from lecture notes

1. Upload your notes and choose the number of questions.
2. Press **Create quiz**, answer, then press **Check answers**.

Every solution shows the sentence and page it is based on. For long notes, the quiz uses pages spread across the document.

## Reports

All processed documents are collected here: what needs a second look, monthly totals, upcoming payments and full lists. To download a table, move the pointer over it and use the download button. Processing the same document again replaces the earlier result.

## If something goes wrong

| Message | What to do |
|---|---|
| Is Ollama running? | Start Ollama and try again. |
| contains no text | The PDF is a scan. Use a digitally created PDF. |
| password protected | Save a copy without a password. |
| too long | Split the PDF into shorter files. |

The models can make mistakes. Check important values against the document before you rely on them.
