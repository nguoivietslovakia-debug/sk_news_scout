import { createBrowserRouter, Navigate } from 'react-router-dom'

import { ProtectedRoute } from './components/ProtectedRoute'
import { AdminLayout } from './components/layout/AdminLayout'
import { AuditLogPage } from './pages/audit/AuditLogPage'
import { LLMUsagePage } from './pages/budget/LLMUsagePage'
import { CategoriesPage } from './pages/categories/CategoriesPage'
import { CrawlRunsPage } from './pages/crawl/CrawlRunsPage'
import { DashboardPage } from './pages/DashboardPage'
import { LoginPage } from './pages/LoginPage'
import { RawArticlesPage } from './pages/raw/RawArticlesPage'
import { RawArticlesRunPage } from './pages/raw/RawArticlesRunPage'
import { ArticleEditorPage } from './pages/review/ArticleEditorPage'
import { ReviewQueuePage } from './pages/review/ReviewQueuePage'
import { SourcesListPage } from './pages/sources/SourcesListPage'
import { UsersPage } from './pages/users/UsersPage'

export const router = createBrowserRouter([
  {
    path: '/login',
    element: <LoginPage />,
  },
  {
    element: <ProtectedRoute />,
    children: [
      {
        element: <AdminLayout />,
        children: [
          { path: '/', element: <DashboardPage /> },
          { path: '/sources', element: <SourcesListPage /> },
          { path: '/review', element: <ReviewQueuePage /> },
          { path: '/review/:articleId', element: <ArticleEditorPage /> },
          { path: '/categories', element: <CategoriesPage /> },
          { path: '/users', element: <UsersPage /> },
          { path: '/audit', element: <AuditLogPage /> },
          { path: '/budget', element: <LLMUsagePage /> },
          { path: '/crawl', element: <CrawlRunsPage /> },
          { path: '/raw', element: <RawArticlesPage /> },
          { path: '/raw/run/:crawlRunId', element: <RawArticlesRunPage /> },
        ],
      },
    ],
  },
  {
    path: '*',
    element: <Navigate replace to="/" />,
  },
])
