import { useCallback, useRef, useState } from 'react'
import { api, type Conversation, type Project, type SearchResult } from '../../api'

/** The list of chats, the projects they are in, and the search through them. */
export function useConversations(setToast: (message: string) => void) {
  const [conversations, setConversations] = useState<Conversation[]>([])
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResults, setSearchResults] = useState<SearchResult[]>([])
  const [projects, setProjects] = useState<Project[]>([])
  const searchTimer = useRef<any>(null)

  const refreshConversations = useCallback(async () => {
    setConversations(await api.conversations())
  }, [])

  const refreshProjects = useCallback(async () => {
    setProjects(await api.projects())
  }, [])

  async function renameConversation(id: string, title: string) {
    try {
      await api.updateConversation(id, { title })
      await refreshConversations()
    } catch (e: any) {
      setToast(`Error: ${e.message}`)
    }
  }

  // Move an existing chat into a project, or back to General (project_id=null).
  async function moveConversation(convId: string, projectId: string | null) {
    try {
      await api.updateConversation(convId, { project_id: projectId })
      await refreshConversations()
    } catch (e: any) {
      setToast(e.message)
    }
  }

  function doSearch(q: string) {
    setSearchQuery(q)
    if (searchTimer.current) clearTimeout(searchTimer.current)
    if (!q.trim()) {
      setSearchResults([])
      return
    }
    searchTimer.current = setTimeout(async () => {
      try {
        setSearchResults(await api.search(q))
      } catch (e: any) {
        setToast(e.message)
      }
    }, 200)
  }

  function endSearch() {
    setSearchQuery('')
    setSearchResults([])
  }

  return {
    conversations, setConversations, refreshConversations, renameConversation, moveConversation,
    projects, setProjects, refreshProjects, searchQuery, searchResults, doSearch, endSearch,
  }
}
