FROM mcr.microsoft.com/dotnet/sdk:10.0-alpine AS build
WORKDIR /src

COPY Directory.Build.props EthicalHacking.sln ./
COPY src/EthicalHacking.Core/EthicalHacking.Core.csproj src/EthicalHacking.Core/
COPY src/EthicalHacking.Infrastructure/EthicalHacking.Infrastructure.csproj src/EthicalHacking.Infrastructure/
COPY src/EthicalHacking.Api/EthicalHacking.Api.csproj src/EthicalHacking.Api/
COPY tests/EthicalHacking.Tests/EthicalHacking.Tests.csproj tests/EthicalHacking.Tests/
RUN dotnet restore src/EthicalHacking.Api/EthicalHacking.Api.csproj

COPY src/ src/
RUN dotnet publish src/EthicalHacking.Api/EthicalHacking.Api.csproj -c Release -o /app/publish --no-restore

FROM mcr.microsoft.com/dotnet/aspnet:10.0-alpine AS runtime
WORKDIR /app

COPY --from=build /app/publish .
USER $APP_UID
EXPOSE 5000
ENTRYPOINT ["dotnet", "EthicalHacking.Api.dll"]
