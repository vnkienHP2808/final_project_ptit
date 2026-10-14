import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { createBrowserRouter, RouterProvider } from 'react-router-dom'
import { LoadingProvider } from '@/shared/context/LoadingContext'
import GlobalLoading from '@/shared/components/loading'
import { router } from './router'
import './styles/index.css'

const appRouter = createBrowserRouter(router)

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <LoadingProvider>
      <GlobalLoading />
      <RouterProvider router={appRouter} />
    </LoadingProvider>
  </StrictMode>
)
