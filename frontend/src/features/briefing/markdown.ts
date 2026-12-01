import { marked } from 'marked';

/**
 * Render Markdown from this repository (tickets and the task brief) to HTML.
 * The input is files that ship with the project, never user input.
 */
export function renderMarkdown(source: string): string {
  const html = marked.parse(source, { async: false, gfm: true }) as string;
  return html.replace(/<a href="([^"]*)"([^>]*)>(.*?)<\/a>/g, (whole, href: string, _rest: string, text: string) => {
    const ticket = /tickets\/([A-Z]+-\d+)\.md$/.exec(href);
    if (ticket) return `<a href="#${ticket[1]}" data-ticket="${ticket[1]}">${text}</a>`;
    if (/^https?:/.test(href)) return whole;
    // Other links point at files in the repository, which this page cannot open.
    return `<span class="repo-path" title="${href.replace(/^(\.\.\/)+/, '')}">${text}</span>`;
  });
}

/** A ticket's body without its first heading, which the drawer already shows as the title. */
export function withoutTitle(body: string): string {
  return body.replace(/^#\s.*\n+/, '');
}
