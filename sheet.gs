// Google Apps Script: adds one lead per request to the "Leads" tab of the sheet it is attached to.
// Set LEADS_TOKEN under Project Settings > Script Properties, then deploy as a web app.
const HEADER = ['logged_at', 'name', 'contact', 'move_in', 'budget', 'room_id', 'status', 'summary'];

function doPost(e) {
  try {
    const body = JSON.parse(e.postData.contents);
    const token = PropertiesService.getScriptProperties().getProperty('LEADS_TOKEN');
    if (!token || body.token !== token) return reply({ ok: false, error: 'bad token' });
    if (!Array.isArray(body.row) || body.row.length !== HEADER.length) {
      return reply({ ok: false, error: 'expected ' + HEADER.length + ' values' });
    }
    const book = SpreadsheetApp.getActiveSpreadsheet();
    const sheet = book.getSheetByName('Leads') || book.insertSheet('Leads');
    if (sheet.getLastRow() === 0) sheet.appendRow(HEADER);
    sheet.appendRow(body.row);
    return reply({ ok: true });
  } catch (err) {
    return reply({ ok: false, error: String(err) });
  }
}

function reply(data) {
  return ContentService.createTextOutput(JSON.stringify(data)).setMimeType(ContentService.MimeType.JSON);
}
