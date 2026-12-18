# Original R9 Agents.jl adapter for R6 synthetic 3-site model.
# Executes actual Agents.jl StandardABM agent scheduler, not stock OXCE.
using Agents

@agent struct Consumer(NoSpaceAgent)
    site::Int
    stock::Int
    demand::Int
    served::Int
end

function consume!(agent::Consumer, model)
    remaining_needed = agent.demand - agent.served
    for distance in 0:model.radius
        remaining_needed == 0 && break
        for source_site in 0:2
            remaining_needed == 0 && break
            abs(source_site - agent.site) == distance || continue
            source = only(a for a in allagents(model) if a.site == source_site)
            granted = min(remaining_needed, source.stock)
            if granted > 0
                source.stock -= granted
                agent.served += granted
                remaining_needed -= granted
                push!(model.events, "$(agent.site)<-$(source_site):$(granted)")
            end
        end
    end
end

function emit_case(stock::Vector{Int}, demand::Vector{Int}, radius::Int, order::String)
    props = Dict{Symbol,Any}(:radius=>radius, :events=>String[])
    # Deliberately create agents in reverse order when requested; id scheduler owns act order.
    model = StandardABM(Consumer, nothing;
        properties=props, agent_step! = consume!, scheduler=Schedulers.ByID())
    sequence = order == "F" ? (0:2) : (2:-1:0)
    for site in sequence
        add_agent!(model; site=site, stock=stock[site+1], demand=demand[site+1], served=0)
    end
    step!(model, 1)
    agents = sort!(collect(allagents(model)), by=a->a.site)
    served = [a.served for a in agents]
    remaining = [a.stock for a in agents]
    @assert sum(served)+sum(remaining)==sum(stock)
    row_id = string(join(stock), "/", join(demand), "/r", radius, "/", order)
    events = "[" * join(["\""*e*"\"" for e in model.events], ",") * "]"
    println("{\"id\":\"$row_id\",\"stock\":[$(join(stock,","))],\"demand\":[$(join(demand,","))],\"radius\":$radius,\"order\":\"$order\",\"served\":[$(join(served,","))],\"remaining\":[$(join(remaining,","))],\"events\":$events}")
end

function main()
    @assert Base.pkgversion(Agents)==v"7.0.3" "Agents.jl version drift"
    for number in 0:728
        n = number
        digits = Int[]
        for _ in 1:6
            push!(digits, n % 3)
            n = div(n,3)
        end
        stock = digits[1:3]
        demand = digits[4:6]
        for radius in 0:2, order in ("F", "R")
            emit_case(stock, demand, radius, order)
        end
    end
end
main()
