import { Link } from "react-router-dom";

const sections = [
  {
    title: "What this app is for",
    body: [
      "This app reads invoice PDFs and fills in a spreadsheet for you. You still check the result before anyone uses the file.",
      "It does not invent missing details. If a date, a name, or a price is not on the invoice, that cell stays empty so you can fill it in yourself.",
    ],
  },
  {
    title: "A normal day's work",
    steps: [
      "Open Upload Invoices.",
      "Drop the PDF files onto the page, or click Select PDFs.",
      "Click Process invoices and wait until it finishes.",
      "Click Review extracted data, or click Download Excel if the rows already look right.",
      "Look at anything marked Needs review, and at any cell highlighted in amber. Click a cell to correct it.",
      "You can also download the Excel file from the review screen.",
    ],
  },
  {
    title: "The buttons on the left",
    body: [
      "Dashboard shows how many invoices were read, how many look fine, how many failed, and how many are waiting for a person to check them.",
      "Upload Invoices is where new PDFs go in.",
      "Extraction History is the list of files already uploaded, plus the Excel files you have downloaded before.",
      "The review table is where you correct the rows. You reach it from the dashboard, from a finished upload, or from History.",
      "Settings is only needed when a shop writes a total or a date in an unusual way.",
      "How to is this page.",
      "Help shows the version installed on this computer, lets you look for a newer version, and opens the notes if the app closes by itself.",
    ],
  },
  {
    title: "Uploading invoices",
    body: [
      "Only PDF files are accepted. A Word file or a photo on its own will be skipped.",
      "You can add many invoices at once. If one file is damaged or locked with a password, the others are still read.",
      "A very large file, or too many files in one go, may be refused. Split them into a smaller batch and try again.",
      "If you upload the exact same file again, it is skipped. You do not get a second copy of the same file.",
      "Use sample invoice loads one practice invoice, so you can see what a finished row looks like before you upload real orders.",
    ],
  },
  {
    title: "When one PDF has many pages",
    body: [
      "Each page is read on its own. A file with 5 invoice pages becomes 5 invoices, not one combined invoice.",
      "The page number is shown next to the file name, so you can open the matching page and compare it with the row.",
      "A blank page, or a page that is not an invoice, is marked No invoice. It is left out of the Excel file.",
      "If one page contains two different order numbers, those orders are not merged. That page is marked Needs review. Split the page and upload the orders separately.",
      "If one page cannot be read, the rest of the file continues.",
    ],
  },
  {
    title: "What the statuses mean",
    body: [
      "Success means the important details were found. Give the row a quick look anyway.",
      "Needs review means something is missing, unclear, or this order number was already extracted. Check it before it goes into Excel.",
      "Failed means that file or page could not be read. A password-protected PDF and a damaged file fail this way.",
      "No invoice means that page is not an invoice.",
      "Processing means the app is still reading the file. You can leave the page open. It updates on its own.",
    ],
  },
  {
    title: "The money columns",
    body: [
      "Item price comes from the Subtotal when the invoice has one. That is the product amount after a shop discount, and before the delivery charge.",
      "If there is no Subtotal, Item price uses the Item total instead. It is never taken from the Order total or the Delivery total.",
      "Shipping price is the delivery charge on its own.",
      "On a one-product invoice that shows Item total 71.54, Subtotal 64.39, Delivery 3.66, and Order total 68.05, the Item price is 64.39. The final 68.05 is kept for checking and is not a column in the spreadsheet.",
      "If an invoice has several products, each row keeps that product's own price when those prices add up to the Subtotal or Item total. If they do not match, Item price is left blank and the row needs a review.",
      "If neither Subtotal nor Item total is present, Item price is left blank.",
      "Currency is the kind of money on the invoice, such as GBP for pounds, USD for US dollars, EUR for euros, or INR for rupees. Amounts are not converted into another currency.",
      "Purchase currency is the money of the final Order total. A spreadsheet can contain pounds on one row and dollars on the next.",
      "A plain $ sign is not always US dollars. If the invoice does not make the currency clear, the currency cells stay empty and the row needs a review.",
    ],
  },
  {
    title: "The other columns",
    body: [
      "Order no. is the order number printed on the invoice.",
      "Order qty. is how many products were in the whole order. Qty is how many of that one product.",
      "Website name is the shop name.",
      "Purchase date is the day the order was placed. It is not the day the parcel is due to leave.",
      "Ship date comes from a line such as Scheduled to dispatch by. If the invoice does not give a dispatch date, the cell stays empty.",
      "Delivery date is filled in only when the invoice clearly states one. The app does not guess a delivery day.",
      "Buyer name, country, city, address, and pin code come from the delivery address. Buyer state is filled only when the invoice shows a state. It is often blank, and that is fine.",
      "The pin code is kept as written. Spaces are removed so RM6 5RY and RM65RY are stored the same way.",
      "Item code is the product code printed on the invoice.",
      "ISBN no is the book number. It is filled in when the product code contains a real one. If the number does not check out, the row is marked for review.",
      "Order item id is filled only when the invoice shows one. It is often blank.",
    ],
  },
  {
    title: "Checking and fixing a row",
    body: [
      "Open the review table. Amber cells are missing a required value, or the app was not sure about what it read.",
      "Click any value to change it. The new value is saved when you leave the cell.",
      "Click the file name to open the invoice page beside the row and compare them.",
      "You can search, sort, and filter. Use the status filter to see only Needs review.",
      "A repeated order number is still included in the Excel file. The row is marked so you can see it was found more than once.",
    ],
  },
  {
    title: "The Excel file",
    body: [
      "Export to Excel downloads one workbook with the 41 columns the upload system expects. Each product is one row. Empty cells stay empty. You do not have to fill them before downloading.",
      "The spreadsheet does not include a purchase-price column. Item price is the product subtotal, and shipping price is the delivery charge.",
      "Dates look like 10 Dec 2026. Prices are numbers. Order numbers, pin codes, item codes, and book numbers stay as text so Excel does not change them.",
      "Rows marked as a duplicate are left out until you approve them. Failed pages and pages with no invoice are left out.",
      "Extraction History keeps the Excel files you have already downloaded, so you can get an older one again.",
    ],
  },
  {
    title: "History",
    body: [
      "History lists every uploaded PDF and the pages inside it.",
      "You can open a page, run a file again, or delete a file that should not stay on this computer.",
      "Deleting a file removes its extracted rows as well. It does not delete an Excel file you already downloaded.",
    ],
  },
  {
    title: "Settings",
    body: [
      "Most people never need to change Settings.",
      "Dates are read as day, then month, then year. 10 Dec 2026 is 10 December 2026.",
      "If a new shop uses different words for the order total or the dispatch date, type those words into Settings and save. Later invoices from that shop are easier to read.",
      "Some invoices are photographs rather than real text. The app tries to read those when that tool is available on the computer. If the words still do not come through, type them into the review table.",
    ],
  },
  {
    title: "A newer version of the app",
    body: [
      "The version at the bottom of the left menu is the one installed on this computer.",
      "When a newer version is ready, the app asks before it downloads anything. Your invoices stay on this computer. They are not replaced.",
      "If that message does not appear, open Help and click Check for updates. The same choice is under the Help menu at the top of the window.",
      "After the download, restart the app when you are ready. You can choose Later and keep working.",
    ],
  },
  {
    title: "If the app closes by itself",
    body: [
      "Open the app again and go to Help.",
      "Click Open log folder. The files there describe what went wrong.",
      "Send that folder to the person who looks after this app. The notes do not include buyer names, addresses, or prices.",
    ],
  },
];

export function HowToPage() {
  return (
    <div className="px-8 py-7">
      <p className="text-xs font-semibold uppercase tracking-[0.18em] text-stone-500">Guide</p>
      <h1 className="mt-1 font-serif text-4xl">How to use this app</h1>
      <p className="mt-2 max-w-2xl text-sm text-stone-600">
        Written for the operations team. No setup knowledge is required.
      </p>
      <div className="mt-6 grid max-w-3xl gap-4">
        {sections.map((section) => (
          <section key={section.title} className="rounded-2xl border border-line bg-card p-5">
            <h2 className="font-semibold">{section.title}</h2>
            {section.steps ? (
              <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm leading-6 text-stone-700">
                {section.steps.map((step) => (
                  <li key={step}>{step}</li>
                ))}
              </ol>
            ) : (
              <div className="mt-3 space-y-2 text-sm leading-6 text-stone-700">
                {section.body?.map((paragraph) => (
                  <p key={paragraph}>{paragraph}</p>
                ))}
              </div>
            )}
          </section>
        ))}
      </div>
      <p className="mt-6 max-w-3xl text-sm text-stone-600">
        To see the version on this computer, or to look for an update, open <Link to="/help" className="font-semibold text-pine">Help</Link>.
      </p>
    </div>
  );
}
