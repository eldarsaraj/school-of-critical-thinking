document.addEventListener('DOMContentLoaded', function () {
  var el = document.getElementById('id_content_markdown');
  if (!el || typeof EasyMDE === 'undefined') return;

  // Extract article ID from URL so autosave doesn't bleed between articles
  var match = window.location.pathname.match(/\/article\/(\d+)\//);
  var articleId = match ? match[1] : 'new';

  new EasyMDE({
    element: el,
    spellChecker: false,
    minHeight: '520px',
    autosave: {
      enabled: true,
      uniqueId: 'article-content-markdown-' + articleId,
      delay: 3000,
    },
    toolbar: [
      'bold', 'italic', 'heading', '|',
      'quote', 'unordered-list', 'ordered-list', '|',
      'link', 'image', '|',
      'preview', 'side-by-side', 'fullscreen', '|',
      'guide',
    ],
    renderingConfig: {
      singleLineBreaks: false,
    },
  });
});
