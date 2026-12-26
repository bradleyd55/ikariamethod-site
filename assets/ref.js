/* Ikaria Method affiliate links (Dec 8, 2026).
   ikariamethod.com/<slug> or any page with ?ref=<slug> remembers the affiliate for 60 days in a cookie shared
   with academy.ikariamethod.com, where the member intake pre-fills "How did you hear about us?".
   Last click wins. No discount codes: the link only records who sent the person. */
(function () {
  var AFF = {
    molly: 'Molly Miller',
    raquel: 'Raquel Perry',
    paul: 'Paul Norris',
    brooke: 'Brooke Howald',
    drnatalie: 'Dr. Natalie Underberg',
    annamaria: 'Anna Maria Greco',
    luc: 'Luc Delairesse',
    rama: 'Rama Pfeiffer'
  };
  var NAME = 'ikaria_ref', DAYS = 60;
  function save(slug) {
    var v = slug + '|' + new Date().toISOString().slice(0, 10);
    var dom = /(^|\.)ikariamethod\.com$/.test(location.hostname) ? '; Domain=ikariamethod.com' : '';
    document.cookie = NAME + '=' + encodeURIComponent(v) + '; Path=/; Max-Age=' + DAYS * 86400 + dom + '; SameSite=Lax; Secure';
    try { localStorage.setItem(NAME, v); } catch (e) {}
  }
  function read() {
    var m = document.cookie.match(/(?:^|; )ikaria_ref=([^;]*)/), v = m ? decodeURIComponent(m[1]) : '';
    if (!v) { try { v = localStorage.getItem(NAME) || ''; } catch (e) {} }
    var p = v.split('|');
    return AFF[p[0]] ? { slug: p[0], name: AFF[p[0]], since: p[1] || '' } : null;
  }
  var q = (new URLSearchParams(location.search).get('ref') || '').toLowerCase().replace(/[^a-z]/g, '');
  if (AFF[q]) save(q);
  window.IKARIA_AFFILIATES = AFF;
  window.ikariaRef = read;
})();
