/* Prenup India disclaimer popup. Loaded by WPCode snippet 9405 only for visitors who have not
   accepted it yet. This file is blocked in robots.txt, so search engines never see the text.
   Accept: remembered for 7 days (cookie pi_disclaimer). Decline: /disclaimer-decline. */
(function () {
  if (/(?:^|;\s*)pi_disclaimer=1/.test(document.cookie)) return;
  if (document.getElementById('pi-disclaimer')) return;
  var css = "#pi-disclaimer{max-width:650px;width:calc(100% - 32px);max-height:calc(100% - 32px);overflow:hidden;padding:0;border:0;border-radius:4px;background:#fff;color:#333;font:13px/1.55 Roboto,Arial,sans-serif;box-shadow:0 10px 40px rgba(0,0,0,.35)}\n#pi-disclaimer[open]{display:flex}\n#pi-disclaimer .pi-d-box{display:flex;flex-direction:column;flex:1;min-width:0;min-height:0}\n#pi-disclaimer .pi-d-title{margin:0;padding:24px 28px 12px}\n#pi-disclaimer .pi-d-text{flex:1 1 auto;min-height:0;overflow:auto;padding:0 28px;outline:none}\n#pi-disclaimer::backdrop{background:rgba(11,11,11,.8)}\n#pi-disclaimer p,#pi-disclaimer ol{margin:0 0 12px}\n#pi-disclaimer ol{padding-left:22px}\n#pi-disclaimer li{margin-bottom:4px}\n#pi-disclaimer .pi-d-title{text-align:center;font-weight:700;font-size:15px}\n#pi-disclaimer a{color:#D21043;text-decoration:underline}\n#pi-disclaimer .pi-d-buttons{display:flex;gap:16px;justify-content:center;padding:12px 28px 24px}\n#pi-disclaimer button{min-width:120px;padding:8px 20px;border:2px solid #8a134c;border-radius:4px;background:#fff;color:#8a134c;font:600 15px/1.2 Roboto,Arial,sans-serif;text-transform:uppercase;cursor:pointer}\n#pi-disclaimer button:hover,#pi-disclaimer button:focus-visible{background:#8a134c;color:#fff;outline:none}\n#pi-disclaimer #pi-disclaimer-accept{background:#8a134c;color:#fff}\n@media (max-width:767px){#pi-disclaimer{max-height:75vh}#pi-disclaimer .pi-d-title{padding:18px 20px 10px}#pi-disclaimer .pi-d-text{padding:0 20px}#pi-disclaimer .pi-d-buttons{padding:12px 20px 18px}}";
  var html = "<dialog id=\"pi-disclaimer\" aria-labelledby=\"pi-disclaimer-title\">\n  <div class=\"pi-d-box\" data-nosnippet>\n    <p id=\"pi-disclaimer-title\" class=\"pi-d-title\">Disclaimer</p>\n    <div class=\"pi-d-text\" tabindex=\"0\" role=\"region\" aria-labelledby=\"pi-disclaimer-title\" autofocus>\n    <p>The user acknowledges that:</p>\n    <ol>\n      <li>Any information obtained or downloaded by the user from our website (prenupindia.com) does not amount to any form of legal opinion or legal advice. By using this service, you agree that the website and its operators will not be held liable for any errors, omissions, or legal issues that arise from the use or enforcement of the prenuptial or quasi-prenuptial agreement, or any other documents issued.</li>\n      <li>While we strive to provide useful tools, we make no claims or guarantees about the applicability, enforceability, or validity of any prenuptial agreement or other document created on this platform. The legal framework concerning prenuptial agreements in India is currently evolving. You agree to assume full responsibility for ensuring the agreement and other documents comply with applicable laws in your jurisdiction and to seek legal counsel before entering into any agreement.</li>\n      <li>Prenuptial agreements are not legally binding in India and may not be enforceable in Indian courts.</li>\n      <li>Our website uses cookies to improve your user experience. By using our site, you agree to our use of cookies. To find out more, please see our <a href=\"/terms-conditions/\">Terms &amp; Conditions</a> and <a href=\"/privacy-policy/\">Privacy Policy</a>.</li>\n      <li>The information contained in this website is the intellectual property of Prenup India.</li>\n    </ol>\n    <p>By clicking \"Accept\" or using this website, you confirm that you have read, understood, and accepted these terms. If you \"Decline\" you will be redirected away from the website.</p>\n    </div>\n    <div class=\"pi-d-buttons\">\n      <button type=\"button\" id=\"pi-disclaimer-decline\">Decline</button>\n      <button type=\"button\" id=\"pi-disclaimer-accept\">Accept</button>\n    </div>\n  </div>\n</dialog>";
  function show() {
    var st = document.createElement('style');
    st.textContent = css;
    document.head.appendChild(st);
    var box = document.createElement('div');
    box.innerHTML = html;
    var d = box.firstElementChild;
    document.body.appendChild(d);
    if (typeof d.showModal !== 'function') return;
    d.addEventListener('cancel', function (e) { e.preventDefault(); }); // Esc doesn't dismiss it
    document.getElementById('pi-disclaimer-accept').addEventListener('click', function () {
      document.cookie = 'pi_disclaimer=1; max-age=604800; path=/; SameSite=Lax';
      d.close();
    });
    document.getElementById('pi-disclaimer-decline').addEventListener('click', function () {
      location.href = '/disclaimer-decline';
    });
    d.showModal();
  }
  if (document.body) show(); else document.addEventListener('DOMContentLoaded', show);
})();
