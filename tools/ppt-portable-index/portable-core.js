/* Portable resource matching. No network access, native protocol or fixed root. */
(function(root, factory) {
  'use strict';
  const api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.PPTCore = api;
})(typeof window !== 'undefined' ? window : this, function() {
  'use strict';
  function safeRelative(value) {
    const p = String(value || '').replace(/\\/g, '/').normalize('NFC');
    if (!p || /^[\/]/.test(p) || /^[A-Za-z][A-Za-z0-9+.-]*:/.test(p) || /[\x00-\x1f]/.test(p)) return null;
    const parts = p.split('/');
    if (parts.some(part => part === '..' || part === '.' || !part)) return null;
    return parts.join('/');
  }
  function pathKey(p) { return p.normalize('NFC').toLowerCase(); }
  function bindFiles(decks, inputFiles) {
    const lookup = new Map();
    for (const deck of decks) {
      const p = safeRelative(deck.path);
      if (!p) continue;
      const key = pathKey(p);
      if (!lookup.has(key)) lookup.set(key, []);
      lookup.get(key).push(deck);
    }
    const candidates = new Map();
    let considered = 0;
    for (const file of Array.from(inputFiles || [])) {
      const p = safeRelative(file.webkitRelativePath || file.relativePath || file.name);
      if (!p || !/\.(pptx?|potx?|ppsx?|pptm)$/i.test(p) || /(?:^|\/)~\$/.test(p)) continue;
      considered++;
      const parts = p.split('/');
      for (let offset = 0; offset < parts.length; offset++) {
        const matchedDecks = lookup.get(pathKey(parts.slice(offset).join('/')));
        if (!matchedDecks) continue;
        for (const deck of matchedDecks) {
          if (!candidates.has(deck.id)) candidates.set(deck.id, []);
          candidates.get(deck.id).push(file);
        }
        break;
      }
    }
    const matches = new Map(), missing = [], ambiguous = [], changed = [];
    for (const deck of decks) {
      const list = candidates.get(deck.id) || [];
      if (!list.length) missing.push(deck.id);
      else if (list.length > 1) ambiguous.push(deck.id);
      else {
        matches.set(deck.id,list[0]);
        if (Number(deck.bytes) > 0 && Number(list[0].size) !== Number(deck.bytes)) changed.push(deck.id);
      }
    }
    return {matches,missing,ambiguous,changed,considered};
  }
  function normalize(value) { return String(value || '').normalize('NFKC').toLowerCase().replace(/\s+/g,' ').trim(); }
  function matchesQuery(text, query) {
    const haystack = normalize(text);
    return normalize(query).split(/\s+/).filter(Boolean).every(term=>haystack.includes(term));
  }
  function fileUrl(rootPath, relative) {
    const rel = safeRelative(relative);
    if (!rel) return null;
    let base = String(rootPath || '').trim().replace(/^(["'])(.*)\1$/, '$2').replace(/\\/g,'/');
    if (!base || /[\x00-\x1f]/.test(base)) return null;
    if (/^file:\/\//i.test(base)) {
      try {
        const u = new URL(base);
        base = (u.hostname ? '//'+u.hostname : '') + decodeURIComponent(u.pathname);
        if (/^\/[A-Za-z]:\//.test(base)) base = base.slice(1);
      } catch (_) { return null; }
    }
    const encode = p => p.split('/').map(encodeURIComponent).join('/');
    base = base.replace(/\/+$/, '');
    if (/^[A-Za-z]:\//.test(base)) return 'file:///'+base.slice(0,2)+'/'+encode(base.slice(3))+'/'+encode(rel);
    if (base.startsWith('//')) {
      const parts = base.slice(2).split('/');
      const host = parts.shift();
      if (!host || /[^\w.\-]/.test(host)) return null;
      return 'file://'+host+'/'+encode(parts.join('/'))+'/'+encode(rel);
    }
    if (base.startsWith('/')) return 'file://'+encode(base)+'/'+encode(rel);
    return null;
  }
  return {safeRelative,bindFiles,normalize,matchesQuery,fileUrl};
});
