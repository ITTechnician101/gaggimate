// fionn-custom: serve the custom icons (icons.js) in place of single Font Awesome icon modules, so the
// upstream components keep their imports. Icons without a replacement resolve to Font Awesome as usual.
import { FIONN_ICONS } from './icons.js';

const PREFIX = '\0fionn-icon:';

export function fionnIcons() {
  return {
    name: 'fionn-icons',
    enforce: 'pre',
    resolveId(id) {
      const name = /^@fortawesome\/free-(?:solid|brands)-svg-icons\/(fa\w+)$/.exec(id)?.[1];
      return name && FIONN_ICONS[name] ? PREFIX + name : null;
    },
    load(id) {
      if (!id.startsWith(PREFIX)) return null;
      const name = id.slice(PREFIX.length);
      return `export const ${name} = ${JSON.stringify(FIONN_ICONS[name])};`;
    },
  };
}
