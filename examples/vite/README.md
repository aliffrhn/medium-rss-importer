# Minimal Vite/React integration

Generate the content inside your Vite project's public directory:

```bash
medium-rss-importer @your-name --output ./public/medium --clean
```

Copy `MediumArticle.jsx` into your application, or adapt its two fetch calls to your router and data layer.

The component expects the article slug as a prop:

```jsx
<MediumArticle slug="my-article" />
```

