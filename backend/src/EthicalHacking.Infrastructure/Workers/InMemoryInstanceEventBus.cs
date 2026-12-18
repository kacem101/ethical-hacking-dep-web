using System.Collections.Concurrent;
using System.Runtime.CompilerServices;
using System.Threading.Channels;
using EthicalHacking.Core.Interfaces;

namespace EthicalHacking.Infrastructure.Workers;

public sealed class InMemoryInstanceEventBus : IInstanceEventBus
{
    private readonly ConcurrentDictionary<Guid, ConcurrentDictionary<Guid, Channel<InstanceEventMessage>>> _subscribers = new();

    public void Publish(Guid instanceId, InstanceEventMessage evt)
    {
        if (!_subscribers.TryGetValue(instanceId, out var channels))
        {
            return;
        }

        foreach (var ch in channels.Values)
        {
            ch.Writer.TryWrite(evt);
        }
    }

    public async IAsyncEnumerable<InstanceEventMessage> SubscribeAsync(
        Guid instanceId,
        [EnumeratorCancellation] CancellationToken ct)
    {
        var subId = Guid.NewGuid();
        var channel = Channel.CreateBounded<InstanceEventMessage>(new BoundedChannelOptions(64)
        {
            FullMode = BoundedChannelFullMode.DropOldest
        });

        var map = _subscribers.GetOrAdd(instanceId, _ => new ConcurrentDictionary<Guid, Channel<InstanceEventMessage>>());
        map[subId] = channel;

        try
        {
            await foreach (var msg in channel.Reader.ReadAllAsync(ct))
            {
                yield return msg;
            }
        }
        finally
        {
            map.TryRemove(subId, out _);
            if (map.IsEmpty)
            {
                _subscribers.TryRemove(instanceId, out _);
            }
        }
    }
}
