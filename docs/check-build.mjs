// Runs after `npm run build`. The build stays green when a rehype plugin drops out
// of the pages (a `rehypePlugins` on `mdx()` replaces the processor's list), so
// look for each plugin's markup on a `.mdx` page with a chip, a table and a code block.
import { readFileSync } from 'node:fs';

const page = 'dist/concepts/configuration/index.html';
const html = readFileSync(page, 'utf8');
const markers = ['<code data-breaks', '<div class="table-scroll">', 'class="expressive-code'];
const missing = markers.filter((marker) => !html.includes(marker));

if (missing.length > 0) {
	console.error(`check-build: missing in ${page}: ${missing.join(', ')}`);
	process.exit(1);
}
