import React from 'react'
import { useQuery } from '@tanstack/react-query'
import { getRecommendations } from '@/queries/recommendation'
import BidCard from './BidCard'
import { Skeleton } from '@/components/ui/skeleton'
import { Sparkles } from 'lucide-react'

const RecommendedAuctions = () => {
  const userStr = localStorage.getItem('user')
  const user = userStr ? JSON.parse(userStr) : null
  
  // Strict rule: Only show for Bidder role
  if (user?.role !== 'Bidder') return null

  const { data, isLoading, error } = useQuery({
    queryKey: ['recommendations', 'me'],
    queryFn: getRecommendations,
    staleTime: 60_000,
  })

  const items = data?.items ?? []

  return (
    <section className="mb-16 mt-12 px-10">
      <div className="flex items-center gap-3 mb-8">
        <Sparkles className="w-6 h-6 text-yellow-400" />
        <h2 className="font-display text-4xl lg:text-5xl font-bold text-white">
          Recommended For You
        </h2>
      </div>

      {isLoading && (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8">
          {[...Array(3)].map((_, i) => (
            <div key={i} className="space-y-4">
              <Skeleton className="h-64 w-full rounded-lg bg-gray-800" />
              <Skeleton className="h-6 w-3/4 bg-gray-800" />
              <Skeleton className="h-4 w-1/2 bg-gray-800" />
            </div>
          ))}
        </div>
      )}

      {!isLoading && !error && items.length === 0 && (
        <p className="text-gray-400 text-sm">
          No active recommendations to show right now.
        </p>
      )}

      {!isLoading && error && (
        <p className="text-gray-500 text-sm">
          Recommendations unavailable right now.
        </p>
      )}

      {!isLoading && items.length > 0 && (
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-8">
          {items.map((auction, index) => (
            <BidCard key={auction._id} auction={auction} delay={index + 1} />
          ))}
        </div>
      )}
    </section>
  )
}

export default RecommendedAuctions
