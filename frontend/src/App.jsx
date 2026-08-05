import { useState, useEffect } from 'react'
import Sidebar from './components/Sidebar'
import ChatArea from './components/ChatArea'
import UploadModal from './components/UploadModal'
import DocumentDetail from './components/DocumentDetail'
import { useDocuments } from './hooks/useDocuments'
import { useChat } from './hooks/useChat'
import { useIsMobile } from './hooks/useMediaQuery'
import { ThemeProvider, useTheme } from './context/ThemeContext'

function AppInner() {
  const [showUpload, setShowUpload] = useState(false)
  const [selectedDocId, setSelectedDocId] = useState(null)
  const [viewingDoc, setViewingDoc] = useState(null)
  const [sidebarOpen, setSidebarOpen] = useState(false)

  const { theme } = useTheme()
  const isMobile = useIsMobile()
  const { documents, uploading, uploadDocument, deleteDocument } = useDocuments()
  const { messages, history, streaming, error, sendMessage, clearMessages, fetchHistory, loadFromHistory } = useChat()

  useEffect(() => { fetchHistory() }, [fetchHistory])

  // The drawer only exists on mobile — leaving it "open" while resizing to
  // desktop would strand the backdrop over the layout.
  useEffect(() => { if (!isMobile) setSidebarOpen(false) }, [isMobile])

  // Stop the page behind the drawer from scrolling under the user's finger.
  useEffect(() => {
    if (!isMobile || !sidebarOpen) return
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = prev }
  }, [isMobile, sidebarOpen])

  const closeSidebar = () => setSidebarOpen(false)

  const handleSend = (query) => sendMessage(query, selectedDocId)

  const handleDeleteDoc = (id) => {
    if (selectedDocId === id) setSelectedDocId(null)
    deleteDocument(id)
  }

  // On mobile every sidebar action should hand the screen back to the chat.
  const handleSelectDoc = (id) => { setSelectedDocId(id); closeSidebar() }
  const handleLoadHistory = (h) => { loadFromHistory(h); closeSidebar() }
  const handleClearChat = () => { clearMessages(); closeSidebar() }
  const handleUploadClick = () => { setShowUpload(true); closeSidebar() }
  const handleViewDoc = (doc) => { setViewingDoc(doc); closeSidebar() }

  return (
    <div style={{ display: 'flex', height: '100%', background: theme.bg, color: theme.text, overflow: 'hidden' }}>
      <style>{`
        ::-webkit-scrollbar { width: 6px; height: 6px; }
        ::-webkit-scrollbar-track { background: transparent; }
        ::-webkit-scrollbar-thumb { background: ${theme.scrollThumb}; border-radius: 3px; }
        @keyframes blink { 0%,100%{opacity:1} 50%{opacity:0} }
        @keyframes pulse { 0%,100%{opacity:1} 50%{opacity:0.4} }
        @keyframes spin { from{transform:rotate(0deg)} to{transform:rotate(360deg)} }
      `}</style>

      {isMobile && sidebarOpen && (
        <div
          onClick={closeSidebar}
          style={{ position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.55)', zIndex: 900 }}
        />
      )}

      <Sidebar
        documents={documents}
        history={history}
        selectedDocId={selectedDocId}
        onSelectDoc={handleSelectDoc}
        onClearChat={handleClearChat}
        onUpload={handleUploadClick}
        onDeleteDoc={handleDeleteDoc}
        onLoadHistory={handleLoadHistory}
        onViewDoc={handleViewDoc}
        isMobile={isMobile}
        open={sidebarOpen}
        onClose={closeSidebar}
      />

      <ChatArea
        messages={messages}
        streaming={streaming}
        onSend={handleSend}
        selectedDoc={selectedDocId}
        documents={documents}
        isMobile={isMobile}
        onOpenSidebar={() => setSidebarOpen(true)}
        onUpload={handleUploadClick}
        uploading={uploading}
      />

      {showUpload && (
        <UploadModal
          onClose={() => setShowUpload(false)}
          onUpload={uploadDocument}
          uploading={uploading}
          isMobile={isMobile}
        />
      )}

      {viewingDoc && (
        <DocumentDetail
          doc={viewingDoc}
          onClose={() => setViewingDoc(null)}
          isMobile={isMobile}
        />
      )}

      {error && (
        <div style={{
          position: 'fixed',
          bottom: isMobile ? 'calc(12px + env(safe-area-inset-bottom))' : 28,
          right: isMobile ? 12 : 28,
          left: isMobile ? 12 : 'auto',
          background: theme.bgSurface,
          border: `1px solid ${theme.error}`, borderRadius: 10, padding: '12px 18px',
          color: theme.error, fontSize: isMobile ? 14 : 15,
          maxWidth: isMobile ? 'none' : 340, zIndex: 999,
        }}>
          {error}
        </div>
      )}
    </div>
  )
}

export default function App() {
  return (
    <ThemeProvider>
      <AppInner />
    </ThemeProvider>
  )
}
