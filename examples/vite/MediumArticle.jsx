import { useEffect, useState } from "react"

export default function MediumArticle({ slug }) {
  const [article, setArticle] = useState(null)
  const [body, setBody] = useState("")

  useEffect(() => {
    let active = true

    async function loadArticle() {
      const metadataResponse = await fetch(`/medium/articles/${slug}/article.json`)
      if (!metadataResponse.ok) throw new Error("Article not found")
      const metadata = await metadataResponse.json()
      const bodyResponse = await fetch(`/medium/${metadata.bodyPath}`)
      if (!bodyResponse.ok) throw new Error("Article body not found")
      const bodyHtml = await bodyResponse.text()

      if (active) {
        setArticle(metadata)
        setBody(bodyHtml)
      }
    }

    loadArticle().catch(console.error)
    return () => {
      active = false
    }
  }, [slug])

  if (!article) return <p>Loading…</p>

  return (
    <article>
      <h1>{article.title}</h1>
      <p>{article.excerpt}</p>
      <div dangerouslySetInnerHTML={{ __html: body }} />
    </article>
  )
}
