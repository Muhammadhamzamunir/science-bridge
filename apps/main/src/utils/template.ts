import ejs from 'ejs';
import path from 'path';

/**
 * Compiles an EJS template from the templates folder into HTML
 * @param templateName - The file name inside /templates/emails (without .ejs)
 * @param data - Dynamic data to pass into the template
 */
export async function renderTemplate<T extends object>(
  templateName: string,
  data: T
): Promise<string> {
  const templatePath = path.join(__dirname, '..', 'templates', 'emails', `${templateName}.ejs`);

  try {
    const html = await ejs.renderFile(templatePath, data, { async: true });
    return html;
  } catch (error) {
    console.error(`❌ Failed to render template: ${templateName}`, error);
    throw new Error('Template rendering failed');
  }
}
