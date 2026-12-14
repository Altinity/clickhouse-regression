# SRS-042 OAuth Authentication in ClickHouse
# Software Requirements Specification

## Table of Contents

* 1 [Introduction](#introduction)
    * 1.1 [Structure of OAuth](#structure-of-oauth)
* 2 [Definitions](#definitions)
* 3 [Overview of the Functionality](#overview-of-the-functionality)
    * 3.1 [Access Token Processors](#access-token-processors)
    * 3.2 [Authentication Modes with OAuth Tokens](#authentication-modes-with-oauth-tokens)
* 4 [Authentication with OAuth](#authentication-with-oauth)
    * 4.1 [Enable Token Auth Setting](#enable-token-auth-setting)
        * 4.1.1 [RQ.SRS-042.OAuth.EnableTokenAuth](#rqsrs-042oauthenabletokenauth)
    * 4.2 [Forward OAuth Identity](#forward-oauth-identity)
        * 4.2.1 [RQ.SRS-042.OAuth.Grafana.ForwardOAuthIdentity](#rqsrs-042oauthgrafanaforwardoauthidentity)
* 5 [Identity Providers](#identity-providers)
    * 5.1 [Number of Identity Providers That Can Be Used Concurrently](#number-of-identity-providers-that-can-be-used-concurrently)
        * 5.1.1 [RQ.SRS-042.OAuth.IdentityProviders.Concurrent](#rqsrs-042oauthidentityprovidersconcurrent)
    * 5.2 [Changing Identity Providers](#changing-identity-providers)
        * 5.2.1 [RQ.SRS-042.OAuth.IdentityProviders.Change](#rqsrs-042oauthidentityproviderschange)
* 6 [Setting Up OAuth Authentication](#setting-up-oauth-authentication)
    * 6.1 [Credentials](#credentials)
        * 6.1.1 [RQ.SRS-042.OAuth.Credentials](#rqsrs-042oauthcredentials)
        * 6.1.2 [Access Token Processors are Missing From ClickHouse Configuration](#access-token-processors-are-missing-from-clickhouse-configuration)
            * 6.1.2.1 [RQ.SRS-042.OAuth.Authentication.UserRoles.NoAccessTokenProcessors](#rqsrs-042oauthauthenticationuserrolesnoaccesstokenprocessors)
    * 6.2 [External User Directory](#external-user-directory)
        * 6.2.1 [RQ.SRS-042.OAuth.Authentication.UserDirectories](#rqsrs-042oauthauthenticationuserdirectories)
            * 6.2.1.1 [Incorrect Configuration in User Directories](#incorrect-configuration-in-user-directories)
                * 6.2.1.1.1 [RQ.SRS-042.OAuth.Authentication.UserDirectories.IncorrectConfiguration.provider](#rqsrs-042oauthauthenticationuserdirectoriesincorrectconfigurationprovider)
                * 6.2.1.1.2 [RQ.SRS-042.OAuth.Authentication.UserDirectories.IncorrectConfiguration.TokenProcessors.token.processor](#rqsrs-042oauthauthenticationuserdirectoriesincorrectconfigurationtokenprocessorstokenprocessor)
                * 6.2.1.1.3 [RQ.SRS-042.OAuth.Authentication.UserDirectories.IncorrectConfiguration.TokenProcessors.token.roles](#rqsrs-042oauthauthenticationuserdirectoriesincorrectconfigurationtokenprocessorstokenroles)
                * 6.2.1.1.4 [RQ.SRS-042.OAuth.Authentication.UserDirectories.IncorrectConfiguration.TokenProcessors.multipleEntries](#rqsrs-042oauthauthenticationuserdirectoriesincorrectconfigurationtokenprocessorsmultipleentries)
            * 6.2.1.2 [Missing Configuration in User Directories](#missing-configuration-in-user-directories)
                * 6.2.1.2.1 [RQ.SRS-042.OAuth.Authentication.UserDirectories.MissingConfiguration.AccessTokenProcessors](#rqsrs-042oauthauthenticationuserdirectoriesmissingconfigurationaccesstokenprocessors)
                * 6.2.1.2.2 [RQ.SRS-042.OAuth.Authentication.UserDirectories.MissingConfiguration.TokenProcessors.provider](#rqsrs-042oauthauthenticationuserdirectoriesmissingconfigurationtokenprocessorsprovider)
                * 6.2.1.2.3 [RQ.SRS-042.OAuth.Authentication.UserDirectories.MissingConfiguration.UserDirectories](#rqsrs-042oauthauthenticationuserdirectoriesmissingconfigurationuserdirectories)
                * 6.2.1.2.4 [RQ.SRS-042.OAuth.Authentication.UserDirectories.MissingConfiguration.UserDirectories.token](#rqsrs-042oauthauthenticationuserdirectoriesmissingconfigurationuserdirectoriestoken)
                * 6.2.1.2.5 [RQ.SRS-042.OAuth.Authentication.UserDirectories.MissingConfiguration.UserDirectories.token.processor](#rqsrs-042oauthauthenticationuserdirectoriesmissingconfigurationuserdirectoriestokenprocessor)
                * 6.2.1.2.6 [RQ.SRS-042.OAuth.Authentication.UserDirectories.MissingConfiguration.UserDirectories.token.roles](#rqsrs-042oauthauthenticationuserdirectoriesmissingconfigurationuserdirectoriestokenroles)
        * 6.2.2 [Roles Mapping](#roles-mapping)
            * 6.2.2.1 [RQ.SRS-042.OAuth.Authentication.UserDirectories.RolesMapping.Validation](#rqsrs-042oauthauthenticationuserdirectoriesrolesmappingvalidation)
        * 6.2.3 [Settings Profiles Mapping](#settings-profiles-mapping)
            * 6.2.3.1 [RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping](#rqsrs-042oauthauthenticationuserdirectoriesprofilesmapping)
            * 6.2.3.2 [RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.Precedence](#rqsrs-042oauthauthenticationuserdirectoriesprofilesmappingprecedence)
            * 6.2.3.3 [RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.MultipleGroups](#rqsrs-042oauthauthenticationuserdirectoriesprofilesmappingmultiplegroups)
            * 6.2.3.4 [RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.RawGroupMatching](#rqsrs-042oauthauthenticationuserdirectoriesprofilesmappingrawgroupmatching)
            * 6.2.3.5 [RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.GroupRemoved](#rqsrs-042oauthauthenticationuserdirectoriesprofilesmappinggroupremoved)
            * 6.2.3.6 [RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.MissingProfile](#rqsrs-042oauthauthenticationuserdirectoriesprofilesmappingmissingprofile)
            * 6.2.3.7 [RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.Enforcement](#rqsrs-042oauthauthenticationuserdirectoriesprofilesmappingenforcement)
            * 6.2.3.8 [RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.Validation](#rqsrs-042oauthauthenticationuserdirectoriesprofilesmappingvalidation)
            * 6.2.3.9 [RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.Distributed](#rqsrs-042oauthauthenticationuserdirectoriesprofilesmappingdistributed)
            * 6.2.3.10 [RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.Distributed.NoStaleProfiles](#rqsrs-042oauthauthenticationuserdirectoriesprofilesmappingdistributednostaleprofiles)
* 7 [Azure](#azure)
    * 7.1 [Setting up an Application in Azure](#setting-up-an-application-in-azure)
        * 7.1.1 [RQ.SRS-042.OAuth.Azure.ApplicationSetup](#rqsrs-042oauthazureapplicationsetup)
    * 7.2 [Support for Azure](#support-for-azure)
        * 7.2.1 [RQ.SRS-042.OAuth.Azure.Token.Supported](#rqsrs-042oauthazuretokensupported)
        * 7.2.2 [Token Constraints and Gateway Workaround For Azure](#token-constraints-and-gateway-workaround-for-azure)
            * 7.2.2.1 [RQ.SRS-042.OAuth.Azure.Tokens.Constraints](#rqsrs-042oauthazuretokensconstraints)
    * 7.3 [Getting Access Token from Azure](#getting-access-token-from-azure)
        * 7.3.1 [RQ.SRS-042.OAuth.Azure.GetAccessToken](#rqsrs-042oauthazuregetaccesstoken)
    * 7.4 [Access Token Processors For Azure](#access-token-processors-for-azure)
        * 7.4.1 [RQ.SRS-042.OAuth.IdentityProviders.AccessTokenProcessors](#rqsrs-042oauthidentityprovidersaccesstokenprocessors)
    * 7.5 [User Groups in Azure](#user-groups-in-azure)
        * 7.5.1 [Setting up User Groups in Azure](#setting-up-user-groups-in-azure)
            * 7.5.1.1 [RQ.SRS-042.OAuth.Authorization.Azure.UserDirectories.UserGroups](#rqsrs-042oauthauthorizationazureuserdirectoriesusergroups)
        * 7.5.2 [Query Execution Based on User Roles in ClickHouse with Azure](#query-execution-based-on-user-roles-in-clickhouse-with-azure)
            * 7.5.2.1 [RQ.SRS-042.OAuth.Authorization.Azure.UserRoles](#rqsrs-042oauthauthorizationazureuserroles)
        * 7.5.3 [Filtering Azure Groups for Role Assignment](#filtering-azure-groups-for-role-assignment)
            * 7.5.3.1 [RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.GroupFiltering](#rqsrs-042oauthazureauthenticationuserrolesgroupfiltering)
        * 7.5.4 [User in Multiple Azure Groups](#user-in-multiple-azure-groups)
            * 7.5.4.1 [RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.MultipleGroups](#rqsrs-042oauthazureauthenticationuserrolesmultiplegroups)
        * 7.5.5 [No Azure Groups Returned for User](#no-azure-groups-returned-for-user)
            * 7.5.5.1 [RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.NoGroups](#rqsrs-042oauthazureauthenticationuserrolesnogroups)
        * 7.5.6 [Azure Subgroup Memberships Not Considered](#azure-subgroup-memberships-not-considered)
            * 7.5.6.1 [RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.SubgroupMemberships](#rqsrs-042oauthazureauthenticationuserrolessubgroupmemberships)
        * 7.5.7 [Dynamic Group Membership Updates For Azure Users](#dynamic-group-membership-updates-for-azure-users)
            * 7.5.7.1 [RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.DynamicMembershipUpdates](#rqsrs-042oauthazureauthenticationuserrolesdynamicmembershipupdates)
        * 7.5.8 [Azure Group Names Match Roles in ClickHouse](#azure-group-names-match-roles-in-clickhouse)
            * 7.5.8.1 [RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.SameName](#rqsrs-042oauthazureauthenticationuserrolessamename)
        * 7.5.9 [No Matching Roles in ClickHouse for Azure Groups](#no-matching-roles-in-clickhouse-for-azure-groups)
            * 7.5.9.1 [RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.NoMatchingRoles](#rqsrs-042oauthazureauthenticationuserrolesnomatchingroles)
        * 7.5.10 [User Cannot View Groups in Azure](#user-cannot-view-groups-in-azure)
            * 7.5.10.1 [RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.NoPermissionToViewGroups](#rqsrs-042oauthazureauthenticationuserrolesnopermissiontoviewgroups)
        * 7.5.11 [In ClickHouse There Is No Default Role Specified for Azure Users](#in-clickhouse-there-is-no-default-role-specified-for-azure-users)
            * 7.5.11.1 [RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.NoDefaultRole](#rqsrs-042oauthazureauthenticationuserrolesnodefaultrole)
    * 7.6 [Azure Identity Management Actions](#azure-identity-management-actions)
        * 7.6.1 [Azure User State Changes](#azure-user-state-changes)
            * 7.6.1.1 [RQ.SRS-042.OAuth.Azure.Actions.UserDisabled](#rqsrs-042oauthazureactionsuserdisabled)
            * 7.6.1.2 [RQ.SRS-042.OAuth.Azure.Actions.UserDeleted](#rqsrs-042oauthazureactionsuserdeleted)
            * 7.6.1.3 [RQ.SRS-042.OAuth.Azure.Actions.UserPasswordReset](#rqsrs-042oauthazureactionsuserpasswordreset)
        * 7.6.2 [Azure Group and Role Membership](#azure-group-and-role-membership)
            * 7.6.2.1 [RQ.SRS-042.OAuth.Azure.Actions.UserAddedToGroup](#rqsrs-042oauthazureactionsuseraddedtogroup)
            * 7.6.2.2 [RQ.SRS-042.OAuth.Azure.Actions.UserRemovedFromGroup](#rqsrs-042oauthazureactionsuserremovedfromgroup)
            * 7.6.2.3 [RQ.SRS-042.OAuth.Azure.Actions.GroupDeleted](#rqsrs-042oauthazureactionsgroupdeleted)
        * 7.6.3 [Azure Application and Consent](#azure-application-and-consent)
            * 7.6.3.1 [RQ.SRS-042.OAuth.Azure.Actions.ApplicationDisabled](#rqsrs-042oauthazureactionsapplicationdisabled)
            * 7.6.3.2 [RQ.SRS-042.OAuth.Azure.Actions.AdminConsentRemoved](#rqsrs-042oauthazureactionsadminconsentremoved)
            * 7.6.3.3 [RQ.SRS-042.OAuth.Azure.Actions.ClientSecretRotated](#rqsrs-042oauthazureactionsclientsecretrotated)
        * 7.6.4 [Azure Token and Session Management](#azure-token-and-session-management)
            * 7.6.4.1 [RQ.SRS-042.OAuth.Azure.Actions.UserSessionRevoked](#rqsrs-042oauthazureactionsusersessionrevoked)
* 8 [Keycloak](#keycloak)
    * 8.1 [Setting up a Realm in Keycloak](#setting-up-a-realm-in-keycloak)
        * 8.1.1 [RQ.SRS-042.OAuth.Keycloak.RealmSetup](#rqsrs-042oauthkeycloakrealmsetup)
    * 8.2 [Access Token Support for Keycloak](#access-token-support-for-keycloak)
        * 8.2.1 [RQ.SRS-042.OAuth.Keycloak.AccessTokenSupport](#rqsrs-042oauthkeycloakaccesstokensupport)
        * 8.2.2 [Access Token Constraints and Gateway Workaround For Keycloak](#access-token-constraints-and-gateway-workaround-for-keycloak)
            * 8.2.2.1 [RQ.SRS-042.OAuth.Keycloak.Tokens.OperationModes](#rqsrs-042oauthkeycloaktokensoperationmodes)
            * 8.2.2.2 [RQ.SRS-042.OAuth.Keycloak.Tokens.OperationModes.Fallback](#rqsrs-042oauthkeycloaktokensoperationmodesfallback)
            * 8.2.2.3 [RQ.SRS-042.OAuth.Keycloak.Tokens.Configuration.Validation](#rqsrs-042oauthkeycloaktokensconfigurationvalidation)
            * 8.2.2.4 [RQ.SRS-042.OAuth.Keycloak.Tokens.Operational.ProviderType](#rqsrs-042oauthkeycloaktokensoperationalprovidertype)
    * 8.3 [Getting Access Token from Keycloak](#getting-access-token-from-keycloak)
        * 8.3.1 [RQ.SRS-042.OAuth.Keycloak.GetAccessToken](#rqsrs-042oauthkeycloakgetaccesstoken)
    * 8.4 [Access Token Processors For Keycloak](#access-token-processors-for-keycloak)
        * 8.4.1 [RQ.SRS-042.OAuth.Keycloak.AccessTokenProcessors](#rqsrs-042oauthkeycloakaccesstokenprocessors)
    * 8.5 [User Groups in Keycloak](#user-groups-in-keycloak)
        * 8.5.1 [Setting up User Groups in Keycloak](#setting-up-user-groups-in-keycloak)
            * 8.5.1.1 [RQ.SRS-042.OAuth.Keycloak.Authentication.UserDirectories.UserGroups](#rqsrs-042oauthkeycloakauthenticationuserdirectoriesusergroups)
        * 8.5.2 [Query Execution Based on User Roles in ClickHouse with Keycloak](#query-execution-based-on-user-roles-in-clickhouse-with-keycloak)
            * 8.5.2.1 [RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles](#rqsrs-042oauthkeycloakauthenticationuserroles)
        * 8.5.3 [Filtering Keycloak Groups for Role Assignment](#filtering-keycloak-groups-for-role-assignment)
            * 8.5.3.1 [RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.GroupFiltering](#rqsrs-042oauthkeycloakauthenticationuserrolesgroupfiltering)
        * 8.5.4 [User in Multiple Keycloak Groups](#user-in-multiple-keycloak-groups)
            * 8.5.4.1 [RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.MultipleGroups](#rqsrs-042oauthkeycloakauthenticationuserrolesmultiplegroups)
        * 8.5.5 [No Keycloak Groups Returned for User](#no-keycloak-groups-returned-for-user)
            * 8.5.5.1 [RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.NoGroups](#rqsrs-042oauthkeycloakauthenticationuserrolesnogroups)
        * 8.5.6 [Keycloak Subgroup Memberships Not Considered](#keycloak-subgroup-memberships-not-considered)
            * 8.5.6.1 [RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.SubgroupMemberships](#rqsrs-042oauthkeycloakauthenticationuserrolessubgroupmemberships)
        * 8.5.7 [Dynamic Group Membership Updates For Keycloak](#dynamic-group-membership-updates-for-keycloak)
            * 8.5.7.1 [RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.NoMatchingClickHouseRoles](#rqsrs-042oauthkeycloakauthenticationuserrolesnomatchingclickhouseroles)
        * 8.5.8 [Keycloak Group Names Match Roles in ClickHouse](#keycloak-group-names-match-roles-in-clickhouse)
            * 8.5.8.1 [RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.SameName](#rqsrs-042oauthkeycloakauthenticationuserrolessamename)
        * 8.5.9 [No Matching Roles in ClickHouse for Keycloak Groups](#no-matching-roles-in-clickhouse-for-keycloak-groups)
            * 8.5.9.1 [RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.NoMatchingRoles](#rqsrs-042oauthkeycloakauthenticationuserrolesnomatchingroles)
        * 8.5.10 [User Cannot View Groups in Keycloak](#user-cannot-view-groups-in-keycloak)
            * 8.5.10.1 [RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.NoPermissionToViewGroups](#rqsrs-042oauthkeycloakauthenticationuserrolesnopermissiontoviewgroups)
        * 8.5.11 [In ClickHouse There Is No Default Role Specified for Keycloak Users](#in-clickhouse-there-is-no-default-role-specified-for-keycloak-users)
            * 8.5.11.1 [RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.NoDefaultRole](#rqsrs-042oauthkeycloakauthenticationuserrolesnodefaultrole)
    * 8.6 [Keycloak Identity Management Actions](#keycloak-identity-management-actions)
        * 8.6.1 [Keycloak User State Changes](#keycloak-user-state-changes)
            * 8.6.1.1 [RQ.SRS-042.OAuth.Keycloak.Actions.UserDisabled](#rqsrs-042oauthkeycloakactionsuserdisabled)
            * 8.6.1.2 [RQ.SRS-042.OAuth.Keycloak.Actions.UserDeleted](#rqsrs-042oauthkeycloakactionsuserdeleted)
        * 8.6.2 [Keycloak Group and Role Membership](#keycloak-group-and-role-membership)
            * 8.6.2.1 [RQ.SRS-042.OAuth.Keycloak.Actions.UserAddedToGroup](#rqsrs-042oauthkeycloakactionsuseraddedtogroup)
            * 8.6.2.2 [RQ.SRS-042.OAuth.Keycloak.Actions.UserRemovedFromGroup](#rqsrs-042oauthkeycloakactionsuserremovedfromgroup)
            * 8.6.2.3 [RQ.SRS-042.OAuth.Keycloak.Actions.GroupDeleted](#rqsrs-042oauthkeycloakactionsgroupdeleted)
        * 8.6.3 [Keycloak Application and Consent](#keycloak-application-and-consent)
            * 8.6.3.1 [RQ.SRS-042.OAuth.Keycloak.Actions.ClientDisabled](#rqsrs-042oauthkeycloakactionsclientdisabled)
            * 8.6.3.2 [RQ.SRS-042.OAuth.Keycloak.Actions.ConsentRevoked](#rqsrs-042oauthkeycloakactionsconsentrevoked)
        * 8.6.4 [Keycloak Token and Session Management](#keycloak-token-and-session-management)
            * 8.6.4.1 [RQ.SRS-042.OAuth.Keycloak.Actions.TokenInvalid](#rqsrs-042oauthkeycloakactionstokeninvalid)
* 9 [Google](#google)
    * 9.1 [Access Token Processor for Google](#access-token-processor-for-google)
        * 9.1.1 [RQ.SRS-042.OAuth.Google.AccessTokenProcessor](#rqsrs-042oauthgoogleaccesstokenprocessor)
    * 9.2 [Google as an External User Directory](#google-as-an-external-user-directory)
        * 9.2.1 [RQ.SRS-042.OAuth.Google.UserDirectory](#rqsrs-042oauthgoogleuserdirectory)
    * 9.3 [Google OpenID Configuration](#google-openid-configuration)
        * 9.3.1 [RQ.SRS-042.OAuth.Google.OpenIDConfiguration](#rqsrs-042oauthgoogleopenidconfiguration)
* 10 [Static Key](#static-key)
    * 10.1 [Access Token Processors For Static Key](#access-token-processors-for-static-key)
        * 10.1.1 [RQ.SRS-042.OAuth.StaticKey.AccessTokenProcessors](#rqsrs-042oauthstatickeyaccesstokenprocessors)
    * 10.2 [Static Key as an External User Directory](#static-key-as-an-external-user-directory)
        * 10.2.1 [RQ.SRS-042.OAuth.StaticKey.UserDirectory](#rqsrs-042oauthstatickeyuserdirectory)
    * 10.3 [Static Key Algorithm Support](#static-key-algorithm-support)
        * 10.3.1 [RQ.SRS-042.OAuth.StaticKey.Algorithms](#rqsrs-042oauthstatickeyalgorithms)
            * 10.3.1.1 [RQ.SRS-042.OAuth.StaticKey.Algorithm.None](#rqsrs-042oauthstatickeyalgorithmnone)
    * 10.4 [Static Key Configuration Parameters](#static-key-configuration-parameters)
        * 10.4.1 [RQ.SRS-042.OAuth.StaticKey.Parameters.StaticKey](#rqsrs-042oauthstatickeyparametersstatickey)
        * 10.4.2 [RQ.SRS-042.OAuth.StaticKey.Parameters.StaticKeyBase64](#rqsrs-042oauthstatickeyparametersstatickeybase64)
        * 10.4.3 [RQ.SRS-042.OAuth.StaticKey.Parameters.PublicKey](#rqsrs-042oauthstatickeyparameterspublickey)
        * 10.4.4 [RQ.SRS-042.OAuth.StaticKey.Parameters.PrivateKey](#rqsrs-042oauthstatickeyparametersprivatekey)
        * 10.4.5 [RQ.SRS-042.OAuth.StaticKey.Parameters.PublicKeyPassword](#rqsrs-042oauthstatickeyparameterspublickeypassword)
        * 10.4.6 [RQ.SRS-042.OAuth.StaticKey.Parameters.PrivateKeyPassword](#rqsrs-042oauthstatickeyparametersprivatekeypassword)
        * 10.4.7 [RQ.SRS-042.OAuth.StaticKey.Parameters.Claims](#rqsrs-042oauthstatickeyparametersclaims)
    * 10.5 [Static Key Configuration Validation](#static-key-configuration-validation)
        * 10.5.1 [RQ.SRS-042.OAuth.StaticKey.Configuration.Validation](#rqsrs-042oauthstatickeyconfigurationvalidation)
* 11 [Static JWKS](#static-jwks)
    * 11.1 [Access Token Processors For Static JWKS](#access-token-processors-for-static-jwks)
        * 11.1.1 [RQ.SRS-042.OAuth.StaticJWKS.AccessTokenProcessors](#rqsrs-042oauthstaticjwksaccesstokenprocessors)
    * 11.2 [Static JWKS as an External User Directory](#static-jwks-as-an-external-user-directory)
        * 11.2.1 [RQ.SRS-042.OAuth.StaticJWKS.UserDirectory](#rqsrs-042oauthstaticjwksuserdirectory)
    * 11.3 [Static JWKS Configuration Parameters](#static-jwks-configuration-parameters)
        * 11.3.1 [RQ.SRS-042.OAuth.StaticJWKS.Parameters.StaticJwks](#rqsrs-042oauthstaticjwksparametersstaticjwks)
        * 11.3.2 [RQ.SRS-042.OAuth.StaticJWKS.Parameters.StaticJwksFile](#rqsrs-042oauthstaticjwksparametersstaticjwksfile)
        * 11.3.3 [RQ.SRS-042.OAuth.StaticJWKS.Parameters.Claims](#rqsrs-042oauthstaticjwksparametersclaims)
        * 11.3.4 [RQ.SRS-042.OAuth.StaticJWKS.Parameters.VerifierLeeway](#rqsrs-042oauthstaticjwksparametersverifierleeway)
    * 11.4 [Static JWKS Configuration Validation](#static-jwks-configuration-validation)
        * 11.4.1 [RQ.SRS-042.OAuth.StaticJWKS.Configuration.Validation](#rqsrs-042oauthstaticjwksconfigurationvalidation)
    * 11.5 [Static JWKS Algorithm Support](#static-jwks-algorithm-support)
        * 11.5.1 [RQ.SRS-042.OAuth.StaticJWKS.Algorithms](#rqsrs-042oauthstaticjwksalgorithms)
* 12 [Remote JWKS](#remote-jwks)
    * 12.1 [Access Token Processors For Remote JWKS](#access-token-processors-for-remote-jwks)
        * 12.1.1 [RQ.SRS-042.OAuth.RemoteJWKS.AccessTokenProcessors](#rqsrs-042oauthremotejwksaccesstokenprocessors)
    * 12.2 [Setting up Remote JWKS](#setting-up-remote-jwks)
        * 12.2.1 [RQ.SRS-042.OAuth.RemoteJWKS.Setup](#rqsrs-042oauthremotejwkssetup)
    * 12.3 [Remote JWKS Configuration Parameters](#remote-jwks-configuration-parameters)
        * 12.3.1 [RQ.SRS-042.OAuth.RemoteJWKS.Parameters.JwksUri](#rqsrs-042oauthremotejwksparametersjwksuri)
        * 12.3.2 [RQ.SRS-042.OAuth.RemoteJWKS.Parameters.JwksRefreshTimeout](#rqsrs-042oauthremotejwksparametersjwksrefreshtimeout)
        * 12.3.3 [RQ.SRS-042.OAuth.RemoteJWKS.Parameters.Claims](#rqsrs-042oauthremotejwksparametersclaims)
        * 12.3.4 [RQ.SRS-042.OAuth.RemoteJWKS.Parameters.VerifierLeeway](#rqsrs-042oauthremotejwksparametersverifierleeway)
    * 12.4 [Remote JWKS Configuration Validation](#remote-jwks-configuration-validation)
        * 12.4.1 [RQ.SRS-042.OAuth.RemoteJWKS.Configuration.Validation](#rqsrs-042oauthremotejwksconfigurationvalidation)
    * 12.5 [Remote JWKS Network Handling](#remote-jwks-network-handling)
        * 12.5.1 [RQ.SRS-042.OAuth.RemoteJWKS.Network.Timeout](#rqsrs-042oauthremotejwksnetworktimeout)
        * 12.5.2 [RQ.SRS-042.OAuth.RemoteJWKS.Network.Retry](#rqsrs-042oauthremotejwksnetworkretry)
        * 12.5.3 [RQ.SRS-042.OAuth.RemoteJWKS.Network.Cache](#rqsrs-042oauthremotejwksnetworkcache)
    * 12.6 [Remote JWKS Error Handling](#remote-jwks-error-handling)
        * 12.6.1 [RQ.SRS-042.OAuth.RemoteJWKS.ErrorHandling.NetworkFailure](#rqsrs-042oauthremotejwkserrorhandlingnetworkfailure)
        * 12.6.2 [RQ.SRS-042.OAuth.RemoteJWKS.ErrorHandling.InvalidResponse](#rqsrs-042oauthremotejwkserrorhandlinginvalidresponse)
        * 12.6.3 [RQ.SRS-042.OAuth.RemoteJWKS.ErrorHandling.ExpiredCache](#rqsrs-042oauthremotejwkserrorhandlingexpiredcache)
* 13 [Token Processor](#token-processor)
    * 13.1 [Common Configuration Parameters](#common-configuration-parameters)
        * 13.1.1 [RQ.SRS-042.OAuth.Common.Parameters.CacheLifetime](#rqsrs-042oauthcommonparameterscachelifetime)
        * 13.1.2 [RQ.SRS-042.OAuth.Common.Parameters.UsernameClaim](#rqsrs-042oauthcommonparametersusernameclaim)
        * 13.1.3 [RQ.SRS-042.OAuth.Common.Parameters.GroupsClaim](#rqsrs-042oauthcommonparametersgroupsclaim)
        * 13.1.4 [RQ.SRS-042.OAuth.Common.Parameters.ExpectedIssuer](#rqsrs-042oauthcommonparametersexpectedissuer)
        * 13.1.5 [RQ.SRS-042.OAuth.Common.Parameters.ExpectedAudience](#rqsrs-042oauthcommonparametersexpectedaudience)
        * 13.1.6 [RQ.SRS-042.OAuth.Common.Parameters.AllowNoExpiration](#rqsrs-042oauthcommonparametersallownoexpiration)
        * 13.1.7 [RQ.SRS-042.OAuth.Common.Parameters.Unfiltered](#rqsrs-042oauthcommonparametersunfiltered)
    * 13.2 [Token Cache Behavior](#token-cache-behavior)
        * 13.2.1 [RQ.SRS-042.OAuth.Common.Cache.Behavior](#rqsrs-042oauthcommoncachebehavior)
    * 13.3 [Configuration Validation](#configuration-validation)
        * 13.3.1 [RQ.SRS-042.OAuth.Common.Configuration.Validation](#rqsrs-042oauthcommonconfigurationvalidation)
* 14 [ClickHouse Actions After Token Validation](#clickhouse-actions-after-token-validation)
    * 14.1 [Incorrect Requests to ClickHouse](#incorrect-requests-to-clickhouse)
        * 14.1.1 [RQ.SRS-042.OAuth.Authentication.IncorrectRequests.Header.Alg](#rqsrs-042oauthauthenticationincorrectrequestsheaderalg)
        * 14.1.2 [RQ.SRS-042.OAuth.Authentication.IncorrectRequests.Header.Typ](#rqsrs-042oauthauthenticationincorrectrequestsheadertyp)
        * 14.1.3 [RQ.SRS-042.OAuth.Authentication.IncorrectRequests.Header.Signature](#rqsrs-042oauthauthenticationincorrectrequestsheadersignature)
        * 14.1.4 [RQ.SRS-042.OAuth.Authentication.IncorrectRequests.Body.Sub](#rqsrs-042oauthauthenticationincorrectrequestsbodysub)
        * 14.1.5 [RQ.SRS-042.OAuth.Authentication.IncorrectRequests.Body.Aud](#rqsrs-042oauthauthenticationincorrectrequestsbodyaud)
        * 14.1.6 [RQ.SRS-042.OAuth.Authentication.IncorrectRequests.Body.Exp](#rqsrs-042oauthauthenticationincorrectrequestsbodyexp)
    * 14.2 [Token Handling](#token-handling)
        * 14.2.1 [RQ.SRS-042.OAuth.Authentication.TokenHandling.Incorrect](#rqsrs-042oauthauthenticationtokenhandlingincorrect)
        * 14.2.2 [RQ.SRS-042.OAuth.Authentication.TokenHandling.EmptyString](#rqsrs-042oauthauthenticationtokenhandlingemptystring)
    * 14.3 [Caching](#caching)
        * 14.3.1 [RQ.SRS-042.OAuth.Authentication.Caching](#rqsrs-042oauthauthenticationcaching)
        * 14.3.2 [Disable Caching](#disable-caching)
            * 14.3.2.1 [RQ.SRS-042.OAuth.Authentication.Caching.CacheEviction.NoCache](#rqsrs-042oauthauthenticationcachingcacheevictionnocache)
        * 14.3.3 [Cache Lifetime](#cache-lifetime)
            * 14.3.3.1 [RQ.SRS-042.OAuth.Authentication.Caching.CacheEviction.CacheLifetime](#rqsrs-042oauthauthenticationcachingcacheevictioncachelifetime)
        * 14.3.4 [Cache Eviction Policy](#cache-eviction-policy)
            * 14.3.4.1 [RQ.SRS-042.OAuth.Authentication.Caching.TokensPerUser](#rqsrs-042oauthauthenticationcachingtokensperuser)
            * 14.3.4.2 [RQ.SRS-042.OAuth.Authentication.Caching.CacheEntryRefresh](#rqsrs-042oauthauthenticationcachingcacheentryrefresh)
            * 14.3.4.3 [RQ.SRS-042.OAuth.Authentication.Caching.LazyCleanup](#rqsrs-042oauthauthenticationcachinglazycleanup)
    * 14.4 [Authentication and Login](#authentication-and-login)
        * 14.4.1 [RQ.SRS-042.OAuth.Authentication.Actions.Authentication](#rqsrs-042oauthauthenticationactionsauthentication)
        * 14.4.2 [RQ.SRS-042.OAuth.Authentication.Actions.Authentication.Client](#rqsrs-042oauthauthenticationactionsauthenticationclient)
* 15 [Client-Side OAuth Login](#client-side-oauth-login)
    * 15.1 [Argument Validation](#argument-validation)
        * 15.1.1 [RQ.SRS-042.OAuth.Client.Login.Mode](#rqsrs-042oauthclientloginmode)
        * 15.1.2 [RQ.SRS-042.OAuth.Client.Login.Conflict.User](#rqsrs-042oauthclientloginconflictuser)
        * 15.1.3 [RQ.SRS-042.OAuth.Client.Login.Conflict.JWT](#rqsrs-042oauthclientloginconflictjwt)
        * 15.1.4 [RQ.SRS-042.OAuth.Client.Login.OAuthCredentials.RequiresLogin](#rqsrs-042oauthclientloginoauthcredentialsrequireslogin)
    * 15.2 [Credentials File](#credentials-file)
        * 15.2.1 [RQ.SRS-042.OAuth.Client.Login.CredentialsFile.Format](#rqsrs-042oauthclientlogincredentialsfileformat)
        * 15.2.2 [RQ.SRS-042.OAuth.Client.Login.CredentialsFile.Missing](#rqsrs-042oauthclientlogincredentialsfilemissing)
        * 15.2.3 [RQ.SRS-042.OAuth.Client.Login.CredentialsFile.Malformed](#rqsrs-042oauthclientlogincredentialsfilemalformed)
        * 15.2.4 [RQ.SRS-042.OAuth.Client.Login.CredentialsFile.MissingClientId](#rqsrs-042oauthclientlogincredentialsfilemissingclientid)
    * 15.3 [Connection Block Segfault Resilience](#connection-block-segfault-resilience)
        * 15.3.1 [RQ.SRS-042.OAuth.Client.Login.Connection.NoSegfault](#rqsrs-042oauthclientloginconnectionnosegfault)
        * 15.3.2 [RQ.SRS-042.OAuth.Client.Login.Connection.HostFallback](#rqsrs-042oauthclientloginconnectionhostfallback)
    * 15.4 [Device Flow](#device-flow)
        * 15.4.1 [RQ.SRS-042.OAuth.Client.Login.DeviceFlow.Authentication](#rqsrs-042oauthclientlogindeviceflowauthentication)
        * 15.4.2 [RQ.SRS-042.OAuth.Client.Login.DeviceFlow.NonJSONResponse](#rqsrs-042oauthclientlogindeviceflownonjsonresponse)
        * 15.4.3 [RQ.SRS-042.OAuth.Client.Login.DeviceFlow.UnreachableEndpoint](#rqsrs-042oauthclientlogindeviceflowunreachableendpoint)
        * 15.4.4 [RQ.SRS-042.OAuth.Client.Login.DeviceFlow.ConfidentialClient](#rqsrs-042oauthclientlogindeviceflowconfidentialclient)
    * 15.5 [Browser Flow](#browser-flow)
        * 15.5.1 [RQ.SRS-042.OAuth.Client.Login.BrowserFlow.Authentication](#rqsrs-042oauthclientloginbrowserflowauthentication)
    * 15.6 [Refresh Token Cache](#refresh-token-cache)
        * 15.6.1 [RQ.SRS-042.OAuth.Client.Login.Cache.Reuse](#rqsrs-042oauthclientlogincachereuse)
        * 15.6.2 [RQ.SRS-042.OAuth.Client.Login.Cache.FilePermissions](#rqsrs-042oauthclientlogincachefilepermissions)
        * 15.6.3 [RQ.SRS-042.OAuth.Client.Login.Cache.CorruptedIgnored](#rqsrs-042oauthclientlogincachecorruptedignored)
    * 15.7 [Cloud Auto-Login](#cloud-auto-login)
        * 15.7.1 [RQ.SRS-042.OAuth.Client.Login.Cloud.AutoLogin](#rqsrs-042oauthclientlogincloudautologin)
        * 15.7.2 [RQ.SRS-042.OAuth.Client.Login.Cloud.NonCloudHost](#rqsrs-042oauthclientlogincloudnoncloudhost)
    * 15.8 [Connection Block OAuth Configuration](#connection-block-oauth-configuration)
        * 15.8.1 [RQ.SRS-042.OAuth.Client.Login.ConnectionBlock.OAuthFields](#rqsrs-042oauthclientloginconnectionblockoauthfields)
        * 15.8.2 [RQ.SRS-042.OAuth.Client.Login.ConnectionBlock.CLIOverride](#rqsrs-042oauthclientloginconnectionblockclioverride)
        * 15.8.3 [RQ.SRS-042.OAuth.Client.Login.ConnectionBlock.InvalidCallbackPort](#rqsrs-042oauthclientloginconnectionblockinvalidcallbackport)
* 16 [SQL-Declared JWT Users](#sql-declared-jwt-users)
    * 16.1 [CREATE USER with JWT Authentication](#create-user-with-jwt-authentication)
        * 16.1.1 [RQ.SRS-042.OAuth.SQLJWTUsers.CreateUser](#rqsrs-042oauthsqljwtuserscreateuser)
    * 16.2 [PROCESSOR Clause](#processor-clause)
        * 16.2.1 [RQ.SRS-042.OAuth.SQLJWTUsers.ProcessorClause](#rqsrs-042oauthsqljwtusersprocessorclause)
    * 16.3 [CLAIMS Clause](#claims-clause)
        * 16.3.1 [RQ.SRS-042.OAuth.SQLJWTUsers.ClaimsClause](#rqsrs-042oauthsqljwtusersclaimsclause)
        * 16.3.2 [RQ.SRS-042.OAuth.SQLJWTUsers.ClaimsClause.NonJWTProcessor](#rqsrs-042oauthsqljwtusersclaimsclausenonjwtprocessor)
    * 16.4 [ALTER USER Re-pinning](#alter-user-re-pinning)
        * 16.4.1 [RQ.SRS-042.OAuth.SQLJWTUsers.AlterUser](#rqsrs-042oauthsqljwtusersalteruser)
    * 16.5 [Authentication Flow for SQL-Declared JWT Users](#authentication-flow-for-sql-declared-jwt-users)
        * 16.5.1 [RQ.SRS-042.OAuth.SQLJWTUsers.AuthenticationFlow](#rqsrs-042oauthsqljwtusersauthenticationflow)
    * 16.6 [Input Validation](#input-validation)
        * 16.6.1 [RQ.SRS-042.OAuth.SQLJWTUsers.Validation.EmptyProcessor](#rqsrs-042oauthsqljwtusersvalidationemptyprocessor)
        * 16.6.2 [RQ.SRS-042.OAuth.SQLJWTUsers.Validation.InvalidClaims](#rqsrs-042oauthsqljwtusersvalidationinvalidclaims)

    
## Introduction

This Software Requirements Specification (SRS) defines the requirements for OAuth 2.0 authentication support in [ClickHouse].

OAuth 2.0 is an industry-standard authorization framework (defined in [RFC 6749](https://datatracker.ietf.org/doc/html/rfc6749)) that enables third-party applications to obtain limited access to an HTTP service, either on behalf of a user or using application credentials. It decouples authentication from authorization, allowing for more secure and flexible access control mechanisms.

Integrating OAuth 2.0 in [ClickHouse] allows the system to delegate user authentication to trusted external identity providers (such as Google, Microsoft, or Okta), streamlining user management and enhancing security.

Through OAuth 2.0, [ClickHouse] can accept access tokens issued by an identity provider and validate them using static or dynamic JSON Web Key Sets (JWKS). The access token—typically a JWT—includes user identity and scope information that [ClickHouse] can use to authorize requests to resources.

This approach supports a wide range of identity federation use cases and enables [ClickHouse] to function within modern enterprise authentication ecosystems.

### Structure of OAuth

OAuth 2.0 defines several roles and token types used in the process of authorizing access to protected resources:

  * **Resource Owner:** The user or system that owns the data or resource.

  * **Client:** The application requesting access on behalf of the resource owner.
  * **Authorization Server:** The server that authenticates the resource owner and issues access tokens to the client.

  * **Resource Server:** The server (e.g., [ClickHouse]) that hosts the protected resources and verifies access tokens.

OAuth 2.0 typically issues two types of tokens:

  * **Access Token:** A short-lived token used by the client to access protected resources. In many implementations, the access token is a JWT that encodes user identity and scopes (permissions).

  * **Refresh Token:** An optional long-lived token used to obtain new access tokens without re-authenticating the user.

## Definitions

- **Identity Provider (IdP):** A service that issues access tokens after authenticating users. Examples include [Azure] Active Directory, Google Identity, and Okta.
- **Access Token:** A token issued by an IdP that grants access to protected resources. It is often a JSON Web Token (JWT) containing user identity and permissions, but in general its structure is provider-specific. 
- **[JWT (JSON Web Token)](https://github.com/Altinity/clickhouse-regression/blob/main/jwt_authentication/requirements/requirements.md):** A compact, URL-safe means of representing claims to be transferred between two parties. It can used in OAuth 2.0 for access tokens.
- [Grafana] User: A user in [Grafana] who can authenticate with [ClickHouse] using OAuth 2.0.
- [ClickHouse] User: A user defined in [ClickHouse] who can authenticate using OAuth 2.0 access tokens.
- **User Directory:** A source of user information that [ClickHouse] can query to retrieve user details and roles. This can be an external IdP or a locally defined user directory.
- User: A person or system that interacts with [ClickHouse] and can authenticate using OAuth 2.0 access tokens.

## Overview of the Functionality

To enable OAuth 2.0 authentication in [ClickHouse], one must define Access Token Processors, which allow [ClickHouse] to validate and trust OAuth 2.0 access tokens issued by external Identity Providers (IdPs), such as [Azure] AD.

Token-based authentication is enabled by default. To disable it, set `enable_token_auth` to `0` in `config.xml`:

```xml
<enable_token_auth>0</enable_token_auth>
```

When disabled:
- Token processors from the `token_processors` section are not parsed.
- `TokenAccessStorage` (token user directory) is not added.
- Authentication via tokens (`--jwt` option in `clickhouse-client` or `Authorization: Bearer` HTTP header) is rejected.

OAuth-based authentication works by allowing users to authenticate using an access token issued by the IdP. [ClickHouse] supports two modes of operation with these tokens:

**Locally Defined Users:** If a user is already defined in [ClickHouse] (via `users.xml`), their authentication method can be set to jwt, enabling token-based authentication.

**Externally Defined Users:** If a user is not defined locally, [ClickHouse] can still authenticate and authorize them by validating the token and retrieving user information from the Identity Provider. If valid, the user is granted access with roles predefined in configuration and groups retrieved from IdP.

All OAuth 2.0 access tokens must be validated through one of the configured `token_processors` in `config.xml`.

### Access Token Processors

Key Parameters:

- **type:** Defines type of token processing workflow (acceptable values: `jwt_static_key`, `jwt_static_jwks`, `jwt_dynamic_jwks`, `openid`, `azure`, `google`). Mandatory. Case-insensitive.

- **token_cache_lifetime:** maximum lifetime of cached token (in seconds). Optional, default: 3600.

- **username_claim:** name of claim (field) that will be treated as ClickHouse username. Optional, default: "sub".

- **groups_claim:** Name of claim (field) that contains list of groups user belongs to. This claim will be looked up in the token itself (in case token is a valid JWT, e.g. in Keycloak) or in response from `/userinfo`. Optional, default: "groups".

- **expected_issuer:** Expected value of the `iss` (issuer) claim in the JWT. If specified, tokens with a different issuer will be rejected. Optional.

- **expected_audience:** Expected value of the `aud` (audience) claim in the JWT. If specified, tokens with a different audience will be rejected. Optional.

- **allow_no_expiration:** If `true`, tokens without the `exp` (expiration) claim are accepted. Otherwise they are rejected. Optional, default: `false`.

### Authentication Modes with OAuth Tokens

1. **Locally Defined Users with JWT Authentication**
Users defined in `users.xml` can authenticate using tokens if `jwt` is specified as their method:

```xml
<clickhouse>
    <my_user>
        <jwt>
            <claims>{"resource_access":{"account": {"roles": ["view-profile"]}}}</claims>
        </jwt>
    </my_user>
</clickhouse>
```

Parameters:
- `claims` — An optional string containing a JSON object that should be contained in the token payload. If defined, presence of these claims in the token is required, i.e. if a token is valid but does not have these claims - authentication will fail. Per-user `claims` are enforced only when the token is a JWT (validated by a JWT processor such as `jwt_static_key` or `jwt_dynamic_jwks`). When the user authenticates with an opaque token (e.g. via `azure`, `openid`, or `google` token processors), claims are not checked.
- `processor` — An optional parameter to bind the user to a specific named token processor. If specified, only that processor will be used for validation.

> **Note:** A user cannot have JWT authentication together with any other authentication method. The presence of any other sections like `password` alongside `jwt` will force [ClickHouse] to shut down.

> **Note:** Users with JWT authentication type cannot be created using SQL. `CREATE USER ... IDENTIFIED WITH jwt` is explicitly blocked. JWT users must be defined in `users.xml` or auto-provisioned via the `token` user directory.

2. **External Identity Provider as a User Directory**

When a user is not defined locally, [ClickHouse] can use the `IdP` as a dynamic source of user info. This requires configuring the `<token>` section in `users_directories` and assigning roles:

```xml
<clickhouse>
    <token_processors>
        <azuure>
            <type>azure</type>
            <token_cache_lifetime>60</token_cache_lifetime>
        </azuure>
    </token_processors>
    <user_directories>
        <token>
            <processor>azuure</processor>
            <common_roles>
                <token_test_role_1 />
            </common_roles>
            <default_profile>my_profile</default_profile>
            <roles_filter>
                \bclickhouse-[a-zA-Z0-9]+\b
            </roles_filter>
            <roles_transform>s/-/_/g</roles_transform>
        </token>
    </user_directories>
</clickhouse>
```

> **Note:** For now, no more than one `<token>` section can be defined inside `user_directories`.

> **Note:** Users with JWT authentication type cannot be created using SQL. `CREATE USER ... IDENTIFIED WITH jwt` is explicitly blocked. JWT users must be defined in `users.xml` or auto-provisioned via the `token` user directory.

## Authentication with OAuth

To authenticate with OAuth, an access token must be obtained from the identity provider and presented to [ClickHouse].

### Enable Token Auth Setting

#### RQ.SRS-042.OAuth.EnableTokenAuth
version: 1.0

[ClickHouse] SHALL support the `enable_token_auth` server setting to control whether token-based (JWT/OAuth) authentication is enabled. When set to `0` (disabled):

- Token processors from the `token_processors` section SHALL NOT be parsed.
- `TokenAccessStorage` (token user directory) SHALL NOT be added.
- Authentication via tokens (`--jwt` option in `clickhouse-client` or `Authorization: Bearer` HTTP header) SHALL be rejected.

When set to `1` (enabled, the default), token-based authentication SHALL function normally.

```xml
<clickhouse>
    <enable_token_auth>0</enable_token_auth>
</clickhouse>
```

### Forward OAuth Identity

#### RQ.SRS-042.OAuth.Grafana.ForwardOAuthIdentity
version: 1.0

When the `Forward OAuth Identity` option is enabled in [Grafana], [Grafana] SHALL include the JWT token in the HTTP Authorization header for requests sent to [ClickHouse]. The token SHALL be used by [ClickHouse] to validate the user's identity and permissions.

<img width="1023" height="266" alt="Screenshot from 2025-07-28 16-12-02" src="https://github.com/user-attachments/assets/6c9f38f1-ceaf-480a-8ca4-6599968cbb61" />

## Identity Providers

[ClickHouse] SHALL support OAuth 2.0 authentication with various identity providers, including but not limited to:

- [Azure] Active Directory (via `azure` token processor type)
- Google Identity (via `google` token processor type or `openid` with Google's discovery endpoint)
- OpenID-compatible providers such as Keycloak (via `openid` token processor type)
- Custom JWT issuers (via `jwt_static_key`, `jwt_static_jwks`, or `jwt_dynamic_jwks` token processor types)

### Number of Identity Providers That Can Be Used Concurrently

#### RQ.SRS-042.OAuth.IdentityProviders.Concurrent
version: 1.0

[ClickHouse] SHALL support the use of only one identity provider at a time for OAuth 2.0 authentication. This means that all access tokens must be issued by the same identity provider configured in the `token_processors` section of `config.xml`.

### Changing Identity Providers

#### RQ.SRS-042.OAuth.IdentityProviders.Change
version: 1.0

[ClickHouse] SHALL allow changing the identity provider by updating the `token_processors` section in the `config.xml` file. After changing the identity provider, [ClickHouse] SHALL require a restart to apply the new configuration.

## Setting Up OAuth Authentication

### Credentials

#### RQ.SRS-042.OAuth.Credentials
version: 1.0

[Grafana] SHALL redirect the user to the Identity Provider authorization endpoint to obtain an access token if the user has provided a valid `CLIENT_ID`, `TENANT_ID` and the `CLIENT_SECRET`.

The values SHALL be stored inside the `.env` file which can be generated as:

```bash
printf "CLIENT_ID=<Client ID (Application ID)>ClientnTENANT_ID=<Tenant ID>ClientnCLIENT_SECRET=<Client Secret>Clientn" > .env
```

#### Access Token Processors are Missing From ClickHouse Configuration

##### RQ.SRS-042.OAuth.Authentication.UserRoles.NoAccessTokenProcessors
version: 1.0

When there are no access token processors defined in [ClickHouse] configuration, [ClickHouse] SHALL not allow the external user to authenticate and access resources.

### External User Directory

An `external user directory` in [ClickHouse] is a remote identity source (such as `LDAP`, `Kerberos`, or an `OAuth Identity Provider`)
used to authenticate and retrieve user information that is not defined locally in [ClickHouse]. When enabled, [ClickHouse] dynamically
validates user credentials and assigns roles based on data from this external system instead of relying solely on locally configured users.

#### RQ.SRS-042.OAuth.Authentication.UserDirectories
version: 1.0

When a user is not defined locally, [ClickHouse] SHALL use the external provider as a dynamic source of user information. This requires configuring the `<token>` section in `users_directories` and assigning appropriate roles.

**Parameters:**

- `processor` — Name of one of processors defined in `token_processors` config section. This parameter is mandatory and cannot be empty.
- `common_roles` — Section with a list of locally defined roles that will be assigned to each user retrieved from the IdP. Optional.
- `default_profile` — Name of a locally defined settings profile that will be assigned to each user retrieved from the IdP. If the profile does not exist, the user is created without it. Optional.
- `profiles_mapping` — Section with `<map>` entries (`from` group, `to` settings profile) assigning profiles by group. See [Settings Profiles Mapping](#settings-profiles-mapping). Optional.
- `roles_mapping` — Section with `<map>` entries (`from` group, `to` role) renaming groups before `roles_filter` and `roles_transform` are applied. Groups without an entry pass unchanged. Optional.
- `roles_filter` — Regex string for groups filtering. Only groups matching this regex will be mapped to roles. Optional.
- `roles_transform` — Sed-style transform pattern to apply to group names before mapping to roles. Format: `s/pattern/replacement/flags`. The `g` flag applies the replacement globally (all occurrences). Example: `s/-/_/g` converts `clickhouse-grp-dba` to `clickhouse_grp_dba`. Optional.
- `networks` — Addresses that users from this directory may connect from, in the same format as `networks` in `users.xml`. Default: any address. Optional.

For example,

```xml
<clickhouse>
    <token_processors>
        <azuure>
            <type>entra</type>
            <tenant_id>aaaabbbb-0000-cccc-1111-dddd2222eeee</tenant_id>
            <expected_audience>api://clickhouse</expected_audience>
        </azuure>
    </token_processors>
    <user_directories>
        <token>
            <processor>azuure</processor>
            <common_roles>
                <token_test_role_1 />
            </common_roles>
            <default_profile>default</default_profile>
            <roles_filter>
                \bclickhouse-[a-zA-Z0-9]+\b
            </roles_filter>
            <roles_transform>s/-/_/g</roles_transform>
        </token>
    </user_directories>
</clickhouse>
```

> **Note:** For now, no more than one `<token>` section can be defined inside `user_directories`. This may change in future.

##### Incorrect Configuration in User Directories

###### RQ.SRS-042.OAuth.Authentication.UserDirectories.IncorrectConfiguration.provider
version: 1.0

[ClickHouse] SHALL not allow the external user to authenticate and access resources if the `provider` attribute is incorrectly defined in the `token_processors` section of the `config.xml` file.

###### RQ.SRS-042.OAuth.Authentication.UserDirectories.IncorrectConfiguration.TokenProcessors.token.processor
version: 1.0

[ClickHouse] SHALL not allow the external user to authenticate and access resources if the `processor` attribute is incorrectly defined in the `token` section of the `user_directories` section of the `config.xml` file.

###### RQ.SRS-042.OAuth.Authentication.UserDirectories.IncorrectConfiguration.TokenProcessors.token.roles
version: 1.0

[ClickHouse] SHALL not allow the external user to authenticate and access resources if the `roles` section is incorrectly defined in the `token` section of the `user_directories` section of the `config.xml` file.

###### RQ.SRS-042.OAuth.Authentication.UserDirectories.IncorrectConfiguration.TokenProcessors.multipleEntries
version: 1.0

[ClickHouse] SHALL not allow the external user to authenticate and access resources if the `token_processors` or `user_directories` sections contain multiple entries that are the same.

For example, if there are multiple `<azuure>` entries in the `token_processors` section or multiple `<token>` entries in the `user_directories` section with the same `processor` attribute.

##### Missing Configuration in User Directories

###### RQ.SRS-042.OAuth.Authentication.UserDirectories.MissingConfiguration.AccessTokenProcessors
version: 1.0

[ClickHouse] SHALL not allow the external user to authenticate and access resources if the `token_processors` section is not defined in the `config.xml` file.

###### RQ.SRS-042.OAuth.Authentication.UserDirectories.MissingConfiguration.TokenProcessors.provider
version: 1.0

[ClickHouse] SHALL not allow the external user to authenticate and access resources if the `provider` attribute is not defined in the `token_processors` section of the `config.xml` file.

###### RQ.SRS-042.OAuth.Authentication.UserDirectories.MissingConfiguration.UserDirectories
version: 1.0

[ClickHouse] SHALL not allow the external user to authenticate and access resources if the `user_directories` section is not defined in the `config.xml` file.

###### RQ.SRS-042.OAuth.Authentication.UserDirectories.MissingConfiguration.UserDirectories.token
version: 1.0

[ClickHouse] SHALL not allow the external user to authenticate and access resources if the `token` section is not defined in the `user_directories` section of the `config.xml` file.

###### RQ.SRS-042.OAuth.Authentication.UserDirectories.MissingConfiguration.UserDirectories.token.processor
version: 1.0

[ClickHouse] SHALL not allow the external user to authenticate and access resources if the `processor` attribute is not defined in the `token` section of the `user_directories` section of the `config.xml` file.

###### RQ.SRS-042.OAuth.Authentication.UserDirectories.MissingConfiguration.UserDirectories.token.roles
version: 1.0

[ClickHouse] SHALL not allow the external user to authenticate and access resources if the `roles` section is not defined in the `token` section of the `user_directories` section of the `config.xml` file.

#### Roles Mapping

##### RQ.SRS-042.OAuth.Authentication.UserDirectories.RolesMapping.Validation
version: 1.0

[ClickHouse] SHALL refuse to start with `BAD_ARGUMENTS` when a `roles_mapping` entry in the `token` user directory is missing its `from` or `to` subelement, has an empty `from` or `to`, or repeats a `from` value already used by another entry.

#### Settings Profiles Mapping

The `profiles_mapping` section of the `token` user directory assigns [ClickHouse] settings profiles to externally defined users by the groups in their token (Altinity/ClickHouse#2664, Altinity/ClickHouse#1032).

```xml
<token>
    <processor>my_processor</processor>
    <default_profile>token_users_profile</default_profile>
    <profiles_mapping>
        <map>
            <from>grafana-viewers</from>
            <to>grafana_profile</to>
        </map>
    </profiles_mapping>
</token>
```

##### RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping
version: 1.0

[ClickHouse] SHALL support a `profiles_mapping` section in the `token` user directory containing `<map>` entries with `from` (an IdP group) and `to` (a settings profile name). A user whose token carries a mapped group SHALL be assigned the mapped profile in addition to `default_profile`.

##### RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.Precedence
version: 1.0

When a setting is defined by several sources, [ClickHouse] SHALL apply the first source in this order: profiles from `profiles_mapping`, then `default_profile`, then the profiles of the user's roles, then the server's default profile.

##### RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.MultipleGroups
version: 1.0

When a user is in several mapped groups, [ClickHouse] SHALL assign all of their profiles, and for a setting defined by more than one of them the profile of the entry that comes later in `profiles_mapping` SHALL win, regardless of the order of the groups in the token.

##### RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.RawGroupMatching
version: 1.0

[ClickHouse] SHALL match the `from` value of a `profiles_mapping` entry against the group exactly as it comes in the token. `roles_mapping`, `roles_filter` and `roles_transform` SHALL NOT apply to `profiles_mapping`.

##### RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.GroupRemoved
version: 1.0

[ClickHouse] SHALL reassign profiles on every login, so a user whose token no longer carries a mapped group SHALL lose that group's profile on the next login.

##### RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.MissingProfile
version: 1.0

When a `profiles_mapping` entry names a settings profile that does not exist, [ClickHouse] SHALL skip that profile, still authenticate the user, and still assign the other profiles that do exist.

##### RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.Enforcement
version: 1.0

[ClickHouse] SHALL enforce the settings and constraints of a mapped profile, for example `readonly = 1` SHALL reject writes and a `CONST` setting SHALL NOT be changeable by the query.

##### RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.Validation
version: 1.0

[ClickHouse] SHALL refuse to start with `BAD_ARGUMENTS` when a `profiles_mapping` entry is missing its `from` or `to` subelement, has an empty `from` or `to`, or repeats a `from` value already used by another entry.

##### RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.Distributed
version: 1.0

In distributed queries, [ClickHouse] SHALL send the settings resulting from the mapped profiles to the other nodes with the query, so that the profiles only need to exist on the node the user connects to.

##### RQ.SRS-042.OAuth.Authentication.UserDirectories.ProfilesMapping.Distributed.NoStaleProfiles
version: 1.0

[ClickHouse] SHALL apply mapped profiles only to the session authenticated with the token carrying the mapped groups. When the user has previously logged in directly to another node with such a token, that node SHALL NOT keep the profiles from that login for later sessions of the user, and its part of a distributed query SHALL NOT use those profiles' settings.


## Azure

[ClickHouse] SHALL support OAuth 2.0 authentication with [Azure] Active Directory ([Azure] AD) as an identity provider.

### Setting up an Application in Azure

#### RQ.SRS-042.OAuth.Azure.ApplicationSetup
version: 1.0

[ClickHouse] SHALL support integration with applications registered in [Azure] Active Directory. To set up an application in [Azure] for OAuth authentication, the following steps SHALL be performed:

```bash
ACCESS_TOKEN="<admin-access-token>"

curl -s -X POST "https://graph.microsoft.com/v1.0/applications" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "displayName": "ClickHouse OAuth App",
    "signInAudience": "AzureADMyOrg",
    "web": {
      "redirectUris": ["http://localhost:3000/login/generic_oauth"]
    }
  }'
```

### Support for Azure

#### RQ.SRS-042.OAuth.Azure.Token.Supported
version: 1.0

[ClickHouse] SHALL support validating access tokens issued by [Azure] AD using an Access Token Processor. The processor SHALL be defined in `config.xml` as follows:

```xml
<clickhouse>
    <token_processors>
        <azuure>
            <type>azure</type>
            <token_cache_lifetime>600</token_cache_lifetime>
            <username_claim>sub</username_claim>
            <groups_claim>groups</groups_claim>
        </azuure>
    </token_processors>
</clickhouse>
```

#### Token Constraints and Gateway Workaround For Azure

##### RQ.SRS-042.OAuth.Azure.Tokens.Constraints
version: 1.0

[ClickHouse] SHALL assume that Azure-issued access tokens are not JWTs, thus cannot be decoded and validated locally.

### Getting Access Token from Azure

#### RQ.SRS-042.OAuth.Azure.GetAccessToken
version: 1.0

To obtain an access token from [Azure] AD, you need to register an application in [Azure] AD and configure the necessary permissions. After that you must collect your `CLIENT_ID`, `TENANT_ID`, and `CLIENT_SECRET`.

You can obtain an access token using the following command:

```bash
TENANT_ID="<tenant-guid>"
CLIENT_ID="<app-client-id>"
CLIENT_SECRET="<app-client-secret>"

curl -s -X POST "https://login.microsoftonline.com/${TENANT_ID}/oauth2/v2.0/token" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "client_id=${CLIENT_ID}" \
  -d "client_secret=${CLIENT_SECRET}" \
  -d "grant_type=client_credentials" \
  -d "scope=https://graph.microsoft.com/.default"
```

### Access Token Processors For Azure

#### RQ.SRS-042.OAuth.IdentityProviders.AccessTokenProcessors
version: 1.0

An Access Token Processor defines how [ClickHouse] validates and interprets access tokens from a specific identity provider. This includes verifying the token's issuer, audience, and cryptographic signature.

Basic structure:

```xml
<clickhouse>
    <token_processors>
        <azure_ad>
            <type>azure</type>
            <token_cache_lifetime>3600</token_cache_lifetime>
        </azure_ad>
    </token_processors>
</clickhouse>
```

### User Groups in Azure

#### Setting up User Groups in Azure

##### RQ.SRS-042.OAuth.Authorization.Azure.UserDirectories.UserGroups
version: 1.0

[ClickHouse] SHALL support user groups defined in [Azure] Active Directory ([Azure] AD) for role-based access control. In order to create a user group in [Azure] AD, you must obtain an [access token with the necessary permissions](#getting-access-token-from-azure) to create groups.

```bash
curl -s -X POST "https://graph.microsoft.com/v1.0/groups" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "displayName": "My App Users",
    "mailEnabled": false,
    "mailNickname": "myAppUsersNickname",
    "securityEnabled": true,
    "description": "Users allowed to access My App"
  }'
```

#### Query Execution Based on User Roles in ClickHouse with Azure

##### RQ.SRS-042.OAuth.Authorization.Azure.UserRoles
version: 1.0

When an external user is authenticated and authorized via OAuth, [ClickHouse] SHALL be able to execute queries based on the roles described in the `users_directories` section.

Role mapping is based on the role name: if a user belongs to a group in [Azure] and there is a role with the same name in ClickHouse (e.g., `Admin`), the user will receive the permissions defined by the ClickHouse role.

The roles defined in the `<common_roles>` section of the `<token>` SHALL determine the permissions granted to the user.

<img width="1480" height="730" alt="Screenshot from 2025-07-30 16-08-58" src="https://github.com/user-attachments/assets/fbd4b3c5-3f8e-429d-8bb6-141c240d0384" />


#### Filtering Azure Groups for Role Assignment

##### RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.GroupFiltering
version: 1.0

When an external user is authenticated via OAuth, [ClickHouse] SHALL filter the groups returned by the [Azure] based on the `roles_filter` regular expression defined in the `<token>` section of the `config.xml` file.

For example,

```xml
<clickhouse>
    <user_directories>
        <token>
            <processor>processor_name</processor>
            <common_roles>
                <token_test_role_1 />
            </common_roles>
            <roles_filter>
                \bclickhouse-[a-zA-Z0-9]+\b
            </roles_filter>
        </token>
    </user_directories>
</clickhouse>
```

The regex pattern `\bclickhouse-[a-zA-Z0-9]+\b` filters [Azure] AD group names to only match those that:

* Begin with exactly "clickhouse-"
* Are followed by one or more alphanumeric characters
* Are complete words (not parts of larger words)

This filter ensures only groups with names like "clickhouse-admin" or "clickhouse-reader" will be mapped to ClickHouse roles, allowing for controlled role-based access.

If the filter is not set, all roles will be matched.

#### User in Multiple Azure Groups

##### RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.MultipleGroups
version: 1.0

When a user belongs to multiple groups in the [Azure], [ClickHouse] SHALL combine all roles that match these group names.
The user SHALL inherit the union of all permissions from these roles.

#### No Azure Groups Returned for User

##### RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.NoGroups
version: 1.0

When an external user is authenticated via OAuth and [Azure] does not return any groups for the user,
[ClickHouse] SHALL assign only the default roles if they are specified in the `<common_roles>` section of the `<token>` configuration. If no default roles are specified, the user SHALL not be able to read or write anything after authentication.

#### Azure Subgroup Memberships Not Considered

##### RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.SubgroupMemberships
version: 1.0

When a user belongs to subgroups in the [Azure], [ClickHouse] SHALL not automatically assign roles based on subgroup memberships. Only direct group memberships SHALL be considered for role assignments.

#### Dynamic Group Membership Updates For Azure Users

##### RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.DynamicMembershipUpdates
version: 1.0

[ClickHouse] SHALL reflect changes in a user's group memberships from the [Azure] dynamically during the next token validation or cache refresh.
Permissions SHALL update automatically without requiring ClickHouse restart or manual reconfiguration.

#### Azure Group Names Match Roles in ClickHouse

##### RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.SameName
version: 1.0

When a user has permission to view groups in the Identity Provider and [ClickHouse] has roles with same names, [ClickHouse] SHALL map the user's Identity Provider group membership to the corresponding [ClickHouse] roles.

#### No Matching Roles in ClickHouse for Azure Groups

##### RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.NoMatchingRoles
version: 1.0

When a user has permission to view groups in Identity Provider but there are no matching roles in [ClickHouse], [ClickHouse] SHALL assign only the default roles if they are specified in the `<common_roles>` section of the `<token>` configuration.

#### User Cannot View Groups in Azure

##### RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.NoPermissionToViewGroups
version: 1.0

When a user does not have permission to view their groups in Identity Provider, [ClickHouse] SHALL assign only the default roles if they are specified in the `<common_roles>` section of the `<token>` configuration.

#### In ClickHouse There Is No Default Role Specified for Azure Users

##### RQ.SRS-042.OAuth.Azure.Authentication.UserRoles.NoDefaultRole
version: 1.0

When an external user is authenticated via OAuth and no roles are specified in the `<common_roles>` section of the `<token>`, no default roles will be assigned to the user.

The role configuration example:

```xml
<clickhouse>
    <token_processors>
        <azuure>
            <type>azure</type>
        </azuure>
    </token_processors>
    <user_directories>
        <token>
            <processor>azuure</processor>
            <common_roles>
            </common_roles>
        </token>
    </user_directories>
</clickhouse>
```

### Azure Identity Management Actions

This section outlines how [ClickHouse] SHALL respond to various actions performed in [Azure] Active Directory that affect user identity, group membership, and token validity.

#### Azure User State Changes

##### RQ.SRS-042.OAuth.Azure.Actions.UserDisabled
version: 1.0

When a user is disabled in [Azure] AD, [ClickHouse] SHALL reject any subsequent authentication attempts with that user's existing access tokens. However, [ClickHouse] MAY allow authentication in case there is a valid cache entry with the token. 

```bash
curl -s -X PATCH "https://graph.microsoft.com/v1.0/users/{user-id}" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "accountEnabled": false
  }'
```

##### RQ.SRS-042.OAuth.Azure.Actions.UserDeleted
version: 1.0

When a user is permanently deleted from [Azure] AD, [ClickHouse] SHALL reject any authentication attempts using their tokens. However, [ClickHouse] MAY allow authentication in case there is a valid cache entry with the token. 

```bash
curl -s -X DELETE "https://graph.microsoft.com/v1.0/users/{user-id}" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}"
```

##### RQ.SRS-042.OAuth.Azure.Actions.UserPasswordReset
version: 1.0

When a user's password is reset in [Azure] AD, [ClickHouse] SHALL continue to validate access tokens without interruption, as password changes do not invalidate existing tokens.

```bash
curl -s -X POST "https://graph.microsoft.com/v1.0/users/{user-id}/authentication/passwordMethods/{method-id}/resetPassword" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "newPassword": "new-password"
  }'
```

#### Azure Group and Role Membership

##### RQ.SRS-042.OAuth.Azure.Actions.UserAddedToGroup
version: 1.0

When a user is added to a group in [Azure] AD, [ClickHouse] SHALL grant the user the corresponding role and associated permissions on their next login, provided the group is mapped to a role in [ClickHouse]. However, in case there is a valid cache entry for the token, [ClickHouse] SHALL update user information only wafter the entry expires. 

```bash
curl -s -X POST "https://graph.microsoft.com/v1.0/groups/{group-id}/members/$ref" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "@odata.id": "https://graph.microsoft.com/v1.0/directoryObjects/{user-id}"
  }'
```

##### RQ.SRS-042.OAuth.Azure.Actions.UserRemovedFromGroup
version: 1.0

When a user is removed from a group in [Azure] AD, [ClickHouse] SHALL revoke the corresponding role and its permissions from the user on their next login. However, in case there is a valid cache entry for the token, [ClickHouse] SHALL update user information only after the entry expires. 

```bash
curl -s -X DELETE "https://graph.microsoft.com/v1.0/groups/{group-id}/members/{user-id}/$ref" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}"
```

##### RQ.SRS-042.OAuth.Azure.Actions.GroupDeleted
version: 1.0

When a group that is mapped to a [ClickHouse] role is deleted in [Azure] AD, users who were members of that group SHALL lose the associated permissions in [ClickHouse] upon their next authentication. However, in case there are valid cache entries for some users, [ClickHouse] SHALL update group information only after the entry expires. 

```bash
curl -s -X DELETE "https://graph.microsoft.com/v1.0/groups/{group-id}" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}"
```

#### Azure Application and Consent

##### RQ.SRS-042.OAuth.Azure.Actions.ApplicationDisabled
version: 1.0

When the client application (service principal) used for OAuth integration is disabled in [Azure] AD, [ClickHouse] SHALL reject all incoming access tokens issued for that application. However, in case there are valid cache entreis for some users, [ClickHouse] SHALL allow them to authenticate until the corresponding entries expires. 

```bash
curl -s -X PATCH "https://graph.microsoft.com/v1.0/servicePrincipals/{sp-id}" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "accountEnabled": false
  }'
```

##### RQ.SRS-042.OAuth.Azure.Actions.AdminConsentRemoved
version: 1.0

If the admin consent for required permissions is revoked in [Azure] AD, [ClickHouse] SHALL reject authentication attempts until consent is granted again. However, in case there are valid cache entreis for some users, [ClickHouse] SHALL allow them to authenticate until the corresponding entries expires. 

```bash
curl -s -X DELETE "https://graph.microsoft.com/v1.0/servicePrincipals/{sp-id}/appRoleAssignments/{assignment-id}" \
    -H "Authorization: Bearer ${ACCESS_TOKEN}"
```

##### RQ.SRS-042.OAuth.Azure.Actions.ClientSecretRotated
version: 1.0

When the client secret for the application is rotated in [Azure] AD, [ClickHouse] SHALL continue to validate tokens signed with the old secret until they expire, and seamlessly accept tokens signed with the new secret.

```bash
curl -s -X POST "https://graph.microsoft.com/v1.0/applications/{app-id}/addPassword" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "passwordCredential": {
      "displayName": "New-Secret"
    }
  }'
```

#### Azure Token and Session Management

##### RQ.SRS-042.OAuth.Azure.Actions.UserSessionRevoked
version: 1.0

When a user's sign-in sessions are revoked in [Azure] AD (for example, via the `revokeSignInSessions` API), [ClickHouse] SHALL reject the user's authentication attempts. However, in case there is a valid cache entry for some users, [ClickHouse] SHALL allow them to authenticate until the corresponding entries expires. 

```bash
curl -s -X POST "https://graph.microsoft.com/v1.0/users/{user-id}/revokeSignInSessions" \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d ''
```

## Keycloak

[ClickHouse] SHALL support OAuth 2.0 authentication with Keycloak (or any other OpenID-compliant provider) as an external user directory.

### Setting up a Realm in Keycloak

#### RQ.SRS-042.OAuth.Keycloak.RealmSetup
version: 1.0

[ClickHouse] SHALL support integration with Keycloak realms. To set up a realm for OAuth authentication, the following steps SHALL be performed:

1. Prepare Realm Configuration JSON:

```json
{
  "realm": "grafana",
  "enabled": true,
  "clients": [
    {
      "clientId": "grafana-client",
      "name": "Grafana",
      "protocol": "openid-connect",
      "publicClient": false,
      "secret": "grafana-secret",
      "redirectUris": ["http://localhost:3000/login/generic_oauth"],
      "baseUrl": "http://localhost:3000",
      "standardFlowEnabled": true,
      "directAccessGrantsEnabled": true,
      "protocolMappers": [
        {
          "name": "groups",
          "protocol": "openid-connect",
          "protocolMapper": "oidc-group-membership-mapper",
          "consentRequired": false,
          "config": {
            "claim.name": "groups",
            "jsonType.label": "String",
            "full.path": "false",
            "id.token.claim": "true",
            "access.token.claim": "true",
            "userinfo.token.claim": "true"
          }
        }
      ]
    }
  ],
  "users": [
    {
      "username": "demo",
      "enabled": true,
      "email": "demo@example.com",
      "firstName": "Demo",
      "lastName": "User",
      "emailVerified": true,
      "groups": ["/grafana-admins", "/can-read"],
      "credentials": [
        {
          "type": "password",
          "value": "demo"
        }
      ]
    }
  ],
  "groups": [
    {
      "name": "grafana-admins",
      "path": "/grafana-admins"
    },
    {
      "name": "can-read",
      "path": "/can-read"
    }
  ]
}
```

2. Import Realm into Keycloak Docker Container:

```bash
docker run --name keycloak \
  -v $(pwd)/realm-export.json:/opt/keycloak/data/import/realm-export.json \
  quay.io/keycloak/keycloak:latest \
  start-dev --import-realm
```

### Access Token Support for Keycloak

#### RQ.SRS-042.OAuth.Keycloak.AccessTokenSupport
version: 1.0

[ClickHouse] SHALL support validating access tokens issued by Keycloak using an Access Token Processor configured for OpenID. The processor SHALL be defined in config.xml as follows:

```xml
<clickhouse>
    <token_processors>
        <keycloak>
            <type>openid</type>
            <userinfo_endpoint>http://keycloak:8080/realms/grafana/protocol/openid-connect/userinfo</userinfo_endpoint>
            <token_introspection_endpoint>http://keycloak:8080/realms/grafana/protocol/openid-connect/token/introspect</token_introspection_endpoint>
            <jwks_uri>http://keycloak:8080/realms/grafana/protocol/openid-connect/certs</jwks_uri>
            <token_cache_lifetime>600</token_cache_lifetime>
            <username_claim>sub</username_claim>
            <groups_claim>groups</groups_claim>
        </keycloak>
    </token_processors>
</clickhouse>
```

#### Access Token Constraints and Gateway Workaround For Keycloak

##### RQ.SRS-042.OAuth.Keycloak.Tokens.OperationModes
version: 1.0

When <type>OpenID</type> is used (for Keycloak) in the `token_processors` section, [ClickHouse] SHALL 
validate tokens and extract user information by calling the configured discovery endpoint (`configuration_endpoint`) or `userinfo_endpoint` and `token_introspection_endpoint`.  

In some cases (i.e. when working with Keycloak) access tokens are JWTs, thus can be decoded and verified locally. If `jwks_uri` is specified / found in response from `configuration_endpoint` AND token is a JWT - [ClickHouse] SHALL attempt to validate the token locally against given JWKS.

##### RQ.SRS-042.OAuth.Keycloak.Tokens.OperationModes.Fallback
version: 1.0

If attempt to validate token locally failed, [ClickHouse] SHALL fall back to processing the token using given user info and token introspection endpoints.

##### RQ.SRS-042.OAuth.Keycloak.Tokens.Configuration.Validation
version: 1.0

Exactly one of the following SHALL be configured per processor:

1. `configuration_endpoint`
2. both `userinfo_endpoint` and `token_introspection_endpoint`, and optionally `jwks_uri`.

If neither (or all three) are set, the configuration SHALL be rejected as invalid.

##### RQ.SRS-042.OAuth.Keycloak.Tokens.Operational.ProviderType
version: 1.0

To use Keycloak as provider, `type` SHALL be set to OpenID (case-insensitive). The processor SHALL obtain endpoints from the Keycloak 
realm's `.well-known/openid-configuration` or from explicitly provided `userinfo_endpoint` and `token_introspection_endpoint`.

### Getting Access Token from Keycloak

#### RQ.SRS-042.OAuth.Keycloak.GetAccessToken
version: 1.0

To obtain an access token from Keycloak, you need to have a configured realm, client, and user.

You can obtain an access token using the following command:

```bash
curl -X POST 'https://keycloak.example.com/realms/myrealm/protocol/openid-connect/token' \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -d 'grant_type=password' \
  -d 'client_id=my-client' \
  -d 'client_secret=xxxxxxx' \
  -d 'username=john' \
  -d 'password=secret'
```

### Access Token Processors For Keycloak

#### RQ.SRS-042.OAuth.Keycloak.AccessTokenProcessors
version: 1.0

An Access Token Processor for Keycloak defines how [ClickHouse] validates and interprets access tokens. This includes specifying the OpenID provider details.

Basic structure:

```xml
<clickhouse>
    <token_processors>
        <keycloak>
            <type>OpenID</type>
            <userinfo_endpoint>http://keycloak:8080/realms/grafana/protocol/openid-connect/userinfo</userinfo_endpoint>
            <token_introspection_endpoint>http://keycloak:8080/realms/grafana/protocol/openid-connect/token/introspect</token_introspection_endpoint>
            <jwks_uri>http://keycloak:8080/realms/grafana/protocol/openid-connect/certs</jwks_uri>
            <token_cache_lifetime>60</token_cache_lifetime>
        </keycloak>
    </token_processors>
</clickhouse>
```

### User Groups in Keycloak

#### Setting up User Groups in Keycloak

##### RQ.SRS-042.OAuth.Keycloak.Authentication.UserDirectories.UserGroups
version: 1.0

[ClickHouse] SHALL support user groups defined in Keycloak for role-based access control. In order to create a user group in Keycloak, you must obtain an access token with the necessary permissions to create groups.

```bash
curl -X POST 'https://keycloak.example.com/admin/realms/myrealm/groups' \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "clickhouse-admin",
    "attributes": {
      "description": ["Users with administrative access to ClickHouse"]
    }
  }'
```

#### Query Execution Based on User Roles in ClickHouse with Keycloak

##### RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles
version: 1.0

When an external user is authenticated via OAuth, [ClickHouse] SHALL be able to execute queries based on the roles 
assigned to the user in the `users_directories` section. Role mapping is based on the role name: 
if a user has a group or permission in Keycloak (or another IdP) and there is a role with the same name in
ClickHouse (e.g., `Admin`), the user will receive the permissions defined by the ClickHouse role.

The roles defined in the `<common_roles>` section of the `<token>` SHALL determine the permissions granted to the user.

#### Filtering Keycloak Groups for Role Assignment

##### RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.GroupFiltering
version: 1.0

When an external user is authenticated via OAuth, [ClickHouse] SHALL filter the groups returned by the `Keycloak` based on the `roles_filter` regular expression defined in the `<token>` section of the `config.xml` file.

For example,

```xml
<clickhouse>
    <user_directories>
        <token>
            <processor>keycloak_processor</processor>
            <common_roles>
                <token_test_role_1 />
            </common_roles>
            <roles_filter>
                \bclickhouse-[a-zA-Z0-9]+\b
            </roles_filter>
        </token>
    </user_directories>
</clickhouse>
```

The regex pattern `\bclickhouse-[a-zA-Z0-9]+\b` filters Keycloak group names to only match those that:

* Begin with exactly "clickhouse-"
* Are followed by one or more alphanumeric characters
* Are complete words (not parts of larger words)

This filter ensures only groups with names like "clickhouse-admin" or "clickhouse-reader" will be mapped to ClickHouse roles, allowing for controlled role-based access.

#### User in Multiple Keycloak Groups

##### RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.MultipleGroups
version: 1.0

When a user belongs to multiple groups in the `Keycloak`, [ClickHouse] SHALL combine all roles that match these group names.
The user SHALL inherit the union of all permissions from these roles.

#### No Keycloak Groups Returned for User

##### RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.NoGroups
version: 1.0

When an external user is authenticated via OAuth and Keycloak does not return any groups for the user,
[ClickHouse] SHALL assign only the default roles that are specified in the `<common_roles>` section of the `<token>` configuration. If no default roles are specified, the user SHALL NOT be able to read or write any data.

#### Keycloak Subgroup Memberships Not Considered

##### RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.SubgroupMemberships
version: 1.0

When a user belongs to subgroups in the `Keycloak`, [ClickHouse] SHALL not automatically assign roles based on subgroup memberships. Only direct group memberships SHALL be considered for role assignments.

#### Dynamic Group Membership Updates For Keycloak

##### RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.NoMatchingClickHouseRoles
version: 1.0

[ClickHouse] SHALL reflect changes in a user's group memberships from the `Keycloak` dynamically during the next token validation or cache refresh.
Permissions SHALL update automatically without requiring ClickHouse restart or manual reconfiguration.

#### Keycloak Group Names Match Roles in ClickHouse

##### RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.SameName
version: 1.0

When a user has permission to view groups in the Identity Provider and [ClickHouse] has roles with same names, [ClickHouse] SHALL map the user's Identity Provider group membership to the corresponding [ClickHouse] roles.

#### No Matching Roles in ClickHouse for Keycloak Groups

##### RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.NoMatchingRoles
version: 1.0

When a user has permission to view groups in Identity Provider but there are no matching roles in [ClickHouse], [ClickHouse] SHALL only assign default roles (listed in `common_roles`) to the user.

#### User Cannot View Groups in Keycloak

##### RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.NoPermissionToViewGroups
version: 1.0

When a user does not have permission to view their groups in Identity Provider, [ClickHouse] SHALL only assign default roles (listed in `common_roles`) to the user.

#### In ClickHouse There Is No Default Role Specified for Keycloak Users

##### RQ.SRS-042.OAuth.Keycloak.Authentication.UserRoles.NoDefaultRole
version: 1.0

When an external user is authenticated via OAuth and no roles are specified in the `<common_roles>` section of the `<token>`, no roles other than mapped from Keycloak groups shall be assigned to the user.

The role configuration example,

```xml
<clickhouse>
    <token_processors>
        <keycloak_processor>
            <type>OpenID</type>
            <userinfo_endpoint>http://keycloak:8080/realms/grafana/protocol/openid-connect/userinfo</userinfo_endpoint>
            <token_introspection_endpoint>http://keycloak:8080/realms/grafana/protocol/openid-connect/token/introspect</token_introspection_endpoint>
            <jwks_uri>http://keycloak:8080/realms/grafana/protocol/openid-connect/certs</jwks_uri>
        </keycloak_processor>
    </token_processors>
    <user_directories>
        <token>
            <processor>keycloak_processor</processor>
            <common_roles>
            </common_roles>
        </token>
    </user_directories>
</clickhouse>
```

### Keycloak Identity Management Actions

This section outlines how [ClickHouse] SHALL respond to various actions performed in Keycloak that affect user identity, group membership, and token validity.

#### Keycloak User State Changes

##### RQ.SRS-042.OAuth.Keycloak.Actions.UserDisabled
version: 1.0

When a user is disabled in Keycloak, [ClickHouse] SHALL reject any subsequent authentication attempts for that user. However, if [ClickHouse] has a valid token cache entry for the user, [ClickHouse] SHALL accept user authentication requests until the cache entry expires.

```bash
curl -X PUT 'https://keycloak.example.com/admin/realms/myrealm/users/{user-id}' \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "enabled": false
  }'
```

##### RQ.SRS-042.OAuth.Keycloak.Actions.UserDeleted
version: 1.0

When a user is permanently deleted from Keycloak, [ClickHouse] SHALL reject any authentication attempts using their tokens. However, if [ClickHouse] has a valid token cache entry for the user, [ClickHouse] SHALL accept user authentication requests until the cache entry expires.

```bash
curl -X DELETE 'https://keycloak.example.com/admin/realms/myrealm/users/{user-id}' \
  -H "Authorization: Bearer ${ACCESS_TOKEN}"
```

#### Keycloak Group and Role Membership

##### RQ.SRS-042.OAuth.Keycloak.Actions.UserAddedToGroup
version: 1.0

When a user is added to a group in Keycloak, [ClickHouse] SHALL grant the user the corresponding role and associated permissions on their next login, provided the group is mapped to a role in [ClickHouse]. However, if [ClickHouse] has a valid token cache entry for the user, [ClickHouse] SHALL update role grants on the next authentication request after cache expires.

```bash
curl -X PUT 'https://keycloak.example.com/admin/realms/myrealm/users/{user-id}/groups/{group-id}' \
  -H "Authorization: Bearer ${ACCESS_TOKEN}"
```

##### RQ.SRS-042.OAuth.Keycloak.Actions.UserRemovedFromGroup
version: 1.0

When a user is removed from a group in Keycloak, [ClickHouse] SHALL revoke the corresponding role and its permissions from the user on their next login. However, if [ClickHouse] has a valid token cache entry for the user, [ClickHouse] SHALL update role grants on the next authentication request after cache expires.

```bash
curl -X DELETE 'https://keycloak.example.com/admin/realms/myrealm/users/{user-id}/groups/{group-id}' \
  -H "Authorization: Bearer ${ACCESS_TOKEN}"
```

##### RQ.SRS-042.OAuth.Keycloak.Actions.GroupDeleted
version: 1.0

When a group that is mapped to a [ClickHouse] role is deleted in Keycloak, users who were members of that group SHALL lose the associated permissions in [ClickHouse] upon their next authentication. However, if [ClickHouse] has a valid token cache entry for the user, [ClickHouse] SHALL remove corresponding role grants on the next authentication request after cache expires.

```bash
curl -X DELETE 'https://keycloak.example.com/admin/realms/myrealm/groups/{group-id}' \
  -H "Authorization: Bearer ${ACCESS_TOKEN}"
```

#### Keycloak Application and Consent

##### RQ.SRS-042.OAuth.Keycloak.Actions.ClientDisabled
version: 1.0

When the client application used for OAuth integration is disabled in Keycloak, [ClickHouse] SHALL reject all incoming access tokens issued for that client. However, if [ClickHouse] has a valid token cache entry for some of the users, [ClickHouse] SHALL accept authentication requests while corresponding cache entries are valid.

```bash
curl -X PUT 'https://keycloak.example.com/admin/realms/myrealm/clients/{client-id}' \
  -H "Authorization: Bearer ${ACCESS_TOKEN}" \
  -H "Content-Type: application/json" \
  -d '{
    "enabled": false
  }'
```

##### RQ.SRS-042.OAuth.Keycloak.Actions.ConsentRevoked
version: 1.0

If a user's consent for the application is revoked in Keycloak, [ClickHouse] SHALL reject authentication attempts until consent is granted again. However, if [ClickHouse] has a valid token cache entry for some of the users, [ClickHouse] SHALL accept authentication requests while corresponding cache entries are valid.
```bash
curl -X DELETE 'https://keycloak.example.com/admin/realms/myrealm/users/{user-id}/consents/{client-id}' \
  -H "Authorization: Bearer ${ACCESS_TOKEN}"
```

#### Keycloak Token and Session Management

##### RQ.SRS-042.OAuth.Keycloak.Actions.TokenInvalid
version: 1.0

If user's token becomes invalidated (for various reasons other than token expiration), [ClickHouse] SHALL reject authentication attempts with that token. However, if [ClickHouse] has a valid token cache entry for the corresponding user, [ClickHouse] SHALL accept authentication requests while corresponding cache entries are valid.

## Google

[ClickHouse] SHALL support OAuth 2.0 authentication with Google Identity as an identity provider using the `google` token processor type.

### Access Token Processor for Google

#### RQ.SRS-042.OAuth.Google.AccessTokenProcessor
version: 1.0

[ClickHouse] SHALL support validating opaque access tokens issued by Google using a dedicated token processor. The `google` processor type SHALL validate tokens by calling Google's `userinfo` (`googleapis.com/oauth2/v3/userinfo`) and `tokeninfo` endpoints. No additional parameters beyond the common ones are required.

```xml
<clickhouse>
    <token_processors>
        <google_processor>
            <type>google</type>
            <token_cache_lifetime>3600</token_cache_lifetime>
            <username_claim>email</username_claim>
        </google_processor>
    </token_processors>
</clickhouse>
```

### Google as an External User Directory

#### RQ.SRS-042.OAuth.Google.UserDirectory
version: 1.0

When a user is not defined locally, [ClickHouse] SHALL use a Google-validated token as a dynamic source of user information, with the user's email extracted via the Google `userinfo` endpoint.

```xml
<clickhouse>
    <token_processors>
        <google_processor>
            <type>google</type>
            <username_claim>email</username_claim>
        </google_processor>
    </token_processors>
    <user_directories>
        <token>
            <processor>google_processor</processor>
            <common_roles>
                <reader />
            </common_roles>
        </token>
    </user_directories>
</clickhouse>
```

### Google OpenID Configuration

#### RQ.SRS-042.OAuth.Google.OpenIDConfiguration
version: 1.0

As an alternative to the `google` type, [ClickHouse] SHALL support Google authentication using the `openid` type with Google's OpenID Connect discovery endpoint. This allows local JWT validation via Google's JWKS.

```xml
<clickhouse>
    <token_processors>
        <google_openid>
            <type>openid</type>
            <configuration_endpoint>https://accounts.google.com/.well-known/openid-configuration</configuration_endpoint>
            <username_claim>email</username_claim>
        </google_openid>
    </token_processors>
</clickhouse>
```

## Static Key

### Access Token Processors For Static Key

#### RQ.SRS-042.OAuth.StaticKey.AccessTokenProcessors
version: 1.0

[ClickHouse] SHALL support validating JWTs using a static key. The configuration requires specifying the algorithm and the key.

```xml
<clickhouse>
    <token_processors>
        <my_static_key_validator>
          <type>jwt_static_key</type>
          <algo>HS256</algo>
          <static_key>my_static_secret</static_key>
        </my_static_key_validator>
    </token_processors>
</clickhouse>
```

### Static Key as an External User Directory

#### RQ.SRS-042.OAuth.StaticKey.UserDirectory
version: 1.0

When a user is not defined locally, [ClickHouse] SHALL use a JWT validated with a static key as a dynamic source of user information. This requires configuring the `<token>` section in `user_directories`.

```xml
<clickhouse>
    <token_processors>
        <my_static_key_validator>
          <type>jwt_static_key</type>
          <algo>HS256</algo>
          <static_key>my_static_secret</static_key>
        </my_static_key_validator>
    </token_processors>
    <user_directories>
        <token>
            <processor>my_static_key_validator</processor>
            <common_roles>
                <my_role />
            </common_roles>
        </token>
    </user_directories>
</clickhouse>
```

### Static Key Algorithm Support

#### RQ.SRS-042.OAuth.StaticKey.Algorithms
version: 1.0

[ClickHouse] SHALL support the following algorithms for static key validation:

| HMAC  | RSA   | ECDSA  | PSS   | EdDSA   |
|-------|-------|--------|-------|---------|
| HS256 | RS256 | ES256  | PS256 | Ed25519 |
| HS384 | RS384 | ES384  | PS384 | Ed448   |
| HS512 | RS512 | ES512  | PS512 |         |
|       |       | ES256K |       |         |

##### RQ.SRS-042.OAuth.StaticKey.Algorithm.None
version: 1.0

[ClickHouse] SHALL  support `None` algorithm.

### Static Key Configuration Parameters

#### RQ.SRS-042.OAuth.StaticKey.Parameters.StaticKey
version: 1.0

[ClickHouse] SHALL support the `static_key` parameter for symmetric algorithms (HS* family). This parameter SHALL be mandatory for `HS*` family algorithms and SHALL contain the secret key used for signature validation.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_hs256_validator>
            <type>jwt_static_key</type>
            <algo>HS256</algo>
            <static_key>my_secret_key_for_jwt_signing</static_key>
        </my_hs256_validator>
    </token_processors>
</clickhouse>
```

#### RQ.SRS-042.OAuth.StaticKey.Parameters.StaticKeyBase64
version: 1.0

[ClickHouse] SHALL support the `static_key_in_base64` parameter to indicate if the `static_key` is base64-encoded. This parameter SHALL be optional with a default value of `False`.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_hs256_validator>
            <type>jwt_static_key</type>
            <algo>HS256</algo>
            <static_key>bXlfc2VjcmV0X2tleV9mb3Jfand0X3NpZ25pbmc=</static_key>
            <static_key_in_base64>true</static_key_in_base64>
        </my_hs256_validator>
    </token_processors>
</clickhouse>
```

In this example, the base64-encoded string `bXlfc2VjcmV0X2tleV9mb3Jfand0X3NpZ25pbmc=` decodes to `my_secret_key_for_jwt_signing`.

#### RQ.SRS-042.OAuth.StaticKey.Parameters.PublicKey
version: 1.0

[ClickHouse] SHALL support the `public_key` parameter for asymmetric algorithms. This parameter SHALL be mandatory except for `HS*` family algorithms and `None` algorithm. The public key SHALL be used to verify JWT signatures.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_rs256_validator>
            <type>jwt_static_key</type>
            <algo>RS256</algo>
            <public_key>-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA...
-----END PUBLIC KEY-----</public_key>
        </my_rs256_validator>
    </token_processors>
</clickhouse>
```

#### RQ.SRS-042.OAuth.StaticKey.Parameters.PrivateKey
version: 1.0

[ClickHouse] SHALL support the `private_key` parameter for asymmetric algorithms. This parameter SHALL be optional and SHALL be used when the private key is needed for additional operations.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_rs256_validator>
            <type>jwt_static_key</type>
            <algo>RS256</algo>
            <public_key>-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA...
-----END PUBLIC KEY-----</public_key>
            <private_key>-----BEGIN PRIVATE KEY-----
MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC...
-----END PRIVATE KEY-----</private_key>
        </my_rs256_validator>
    </token_processors>
</clickhouse>
```

#### RQ.SRS-042.OAuth.StaticKey.Parameters.PublicKeyPassword
version: 1.0

[ClickHouse] SHALL support the `public_key_password` parameter to specify the password for the public key. This parameter SHALL be optional.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_rs256_validator>
            <type>jwt_static_key</type>
            <algo>RS256</algo>
            <public_key>-----BEGIN ENCRYPTED PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA...
-----END ENCRYPTED PUBLIC KEY-----</public_key>
            <public_key_password>my_public_key_password</public_key_password>
        </my_rs256_validator>
    </token_processors>
</clickhouse>
```

#### RQ.SRS-042.OAuth.StaticKey.Parameters.PrivateKeyPassword
version: 1.0

[ClickHouse] SHALL support the `private_key_password` parameter to specify the password for the private key. This parameter SHALL be optional.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_rs256_validator>
            <type>jwt_static_key</type>
            <algo>RS256</algo>
            <public_key>-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA...
-----END PUBLIC KEY-----</public_key>
            <private_key>-----BEGIN ENCRYPTED PRIVATE KEY-----
MIIEvQIBADANBgkqhkiG9w0BAQEFAASCBKcwggSjAgEAAoIBAQC...
-----END ENCRYPTED PRIVATE KEY-----</private_key>
            <private_key_password>my_private_key_password</private_key_password>
        </my_rs256_validator>
    </token_processors>
</clickhouse>
```


#### RQ.SRS-042.OAuth.StaticKey.Parameters.Claims
version: 1.0

[ClickHouse] SHALL support the `claims` parameter as a string containing a JSON object that should be contained in the token payload. If this parameter is defined, tokens without corresponding payload SHALL be considered invalid. This parameter SHALL be optional.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_static_jwks_validator>
            <type>jwt_static_key</type>
            <algo>HS256</algo>
            <static_key>my_secret_key_for_jwt_signing</static_key>
            <claims>{"iss": "https://my-auth-server.com", "aud": "clickhouse-app"}</claims>
        </my_static_jwks_validator>
    </token_processors>
</clickhouse>
```

### Static Key Configuration Validation

#### RQ.SRS-042.OAuth.StaticKey.Configuration.Validation
version: 1.0

[ClickHouse] SHALL validate static key configuration as follows:

* For `HS*` family algorithms: `static_key` SHALL be mandatory
* For asymmetric algorithms (RS*, ES*, PS*, Ed*): `public_key` SHALL be mandatory
* `algo` parameter SHALL be mandatory and SHALL contain a supported algorithm value
* If `static_key_in_base64` is `True`, [ClickHouse] SHALL decode the `static_key` from base64 before use

**Valid Configuration Examples:**

**HS256 with static key:**
```xml
<clickhouse>
    <token_processors>
        <hs256_validator>
            <type>jwt_static_key</type>
            <algo>HS256</algo>
            <static_key>my_secret_key</static_key>
        </hs256_validator>
    </token_processors>
</clickhouse>
```

**RS256 with public key:**
```xml
<clickhouse>
    <token_processors>
        <rs256_validator>
            <type>jwt_static_key</type>
            <algo>RS256</algo>
            <public_key>-----BEGIN PUBLIC KEY-----
MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEA...
-----END PUBLIC KEY-----</public_key>
        </rs256_validator>
    </token_processors>
</clickhouse>
```

**Invalid Configuration Examples:**

**Missing static_key for HS256:**
```xml
<clickhouse>
    <token_processors>
        <invalid_hs256_validator>
            <type>jwt_static_key</type>
            <algo>HS256</algo>
            <!-- Missing static_key - will be rejected -->
        </invalid_hs256_validator>
    </token_processors>
</clickhouse>
```

**Missing public_key for RS256:**
```xml
<clickhouse>
    <token_processors>
        <invalid_rs256_validator>
            <type>jwt_static_key</type>
            <algo>RS256</algo>
            <!-- Missing public_key - will be rejected -->
        </invalid_rs256_validator>
    </token_processors>
</clickhouse>
```


## Static JWKS

### Access Token Processors For Static JWKS

#### RQ.SRS-042.OAuth.StaticJWKS.AccessTokenProcessors
version: 1.0

[ClickHouse] SHALL support validating JWTs using a static JSON Web Key Set (JWKS). The configuration can be provided directly or from a file.

```xml
<clickhouse>
    <token_processors>
        <my_static_jwks_validator>
          <type>jwt_static_jwks</type>
          <static_jwks>{"keys": [{"kty": "RSA", "alg": "RS256", "kid": "mykid", "n": "_public_key_mod_", "e": "AQAB"}]}</static_jwks>
        </my_static_jwks_validator>
    </token_processors>
</clickhouse>
```

### Static JWKS as an External User Directory

#### RQ.SRS-042.OAuth.StaticJWKS.UserDirectory
version: 1.0

When a user is not defined locally, [ClickHouse] SHALL use a JWT validated with a static JWKS as a dynamic source of user information. This requires configuring the `<token>` section in `user_directories`.

```xml
<clickhouse>
    <token_processors>
        <my_static_jwks_validator>
          <type>jwt_static_jwks</type>
          <static_jwks>{"keys": [{"kty": "RSA", "alg": "RS256", "kid": "mykid", "n": "_public_key_mod_", "e": "AQAB"}]}</static_jwks>
        </my_static_jwks_validator>
    </token_processors>
    <user_directories>
        <token>
            <processor>my_static_jwks_validator</processor>
            <common_roles>
                <my_role />
            </common_roles>
        </token>
    </user_directories>
</clickhouse>
```

### Static JWKS Configuration Parameters

#### RQ.SRS-042.OAuth.StaticJWKS.Parameters.StaticJwks
version: 1.0

[ClickHouse] SHALL support the `static_jwks` parameter to specify the JWKS content directly in JSON format. This parameter SHALL contain a valid JSON Web Key Set structure.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_static_jwks_validator>
            <type>jwt_static_jwks</type>
            <static_jwks>{
                "keys": [
                    {
                        "kty": "RSA",
                        "alg": "RS256",
                        "kid": "my-key-id-1",
                        "use": "sig",
                        "n": "t6Q8P-vqQ9KpSWmo1-bqR6ySVRKcJEFNNXmWFQKPVTOw",
                        "e": "AQAB"
                    }
                ]
            }</static_jwks>
        </my_static_jwks_validator>
    </token_processors>
</clickhouse>
```

#### RQ.SRS-042.OAuth.StaticJWKS.Parameters.StaticJwksFile
version: 1.0

[ClickHouse] SHALL support the `static_jwks_file` parameter to specify the path to a file containing the JWKS content. The file SHALL contain valid JSON Web Key Set data.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_static_jwks_validator>
            <type>jwt_static_jwks</type>
            <static_jwks_file>/etc/clickhouse-server/jwks.json</static_jwks_file>
        </my_static_jwks_validator>
    </token_processors>
</clickhouse>
```

**File content example (`/etc/clickhouse-server/jwks.json`):**
```json
{
    "keys": [
        {
            "kty": "RSA",
            "alg": "RS256",
            "kid": "my-key-id-1",
            "use": "sig",
            "n": "t6Q8P-vqQ9KpSWmo1-bqR6ySVRKcJEFNNXmWFQKPVTOw",
            "e": "AQAB"
        },
        {
            "kty": "RSA",
            "alg": "RS384",
            "kid": "my-key-id-2",
            "use": "sig",
            "n": "another-modulus-value",
            "e": "AQAB"
        }
    ]
}
```

#### RQ.SRS-042.OAuth.StaticJWKS.Parameters.Claims
version: 1.0

[ClickHouse] SHALL support the `claims` parameter as a string containing a JSON object that should be contained in the token payload. If this parameter is defined, tokens without corresponding payload SHALL be considered invalid. This parameter SHALL be optional.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_static_jwks_validator>
            <type>jwt_static_jwks</type>
            <static_jwks>{"keys": [{"kty": "RSA", "alg": "RS256", "kid": "mykid", "n": "_public_key_mod_", "e": "AQAB"}]}</static_jwks>
            <claims>{"iss": "https://my-auth-server.com", "aud": "clickhouse-app"}</claims>
        </my_static_jwks_validator>
    </token_processors>
</clickhouse>
```

In this example, tokens must contain both `iss` (issuer) and `aud` (audience) claims with the specified values to be considered valid.

#### RQ.SRS-042.OAuth.StaticJWKS.Parameters.VerifierLeeway
version: 1.0

[ClickHouse] SHALL support the `verifier_leeway` parameter to specify clock skew tolerance in seconds. This parameter SHALL be useful for handling small differences in system clocks between ClickHouse and the token issuer. This parameter SHALL be optional.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_static_jwks_validator>
            <type>jwt_static_jwks</type>
            <static_jwks>{"keys": [{"kty": "RSA", "alg": "RS256", "kid": "mykid", "n": "_public_key_mod_", "e": "AQAB"}]}</static_jwks>
            <verifier_leeway>30</verifier_leeway>
        </my_static_jwks_validator>
    </token_processors>
</clickhouse>
```

In this example, a 30-second clock skew tolerance is allowed, meaning tokens can be up to 30 seconds expired or not yet valid due to clock differences.

### Static JWKS Configuration Validation

#### RQ.SRS-042.OAuth.StaticJWKS.Configuration.Validation
version: 1.0

[ClickHouse] SHALL validate static JWKS configuration as follows:

* Only one of `static_jwks` or `static_jwks_file` SHALL be present in one verifier
* If both or neither are specified, [ClickHouse] SHALL reject the configuration as invalid
* Only RS* and ES* family algorithms SHALL be supported for JWKS-based validation
* The JWKS content SHALL be valid JSON format
* If `static_jwks_file` is specified, the file SHALL exist and be readable

**Valid Configuration Examples:**

**Using static_jwks:**
```xml
<clickhouse>
    <token_processors>
        <valid_jwks_validator>
            <type>jwt_static_jwks</type>
            <static_jwks>{"keys": [{"kty": "RSA", "alg": "RS256", "kid": "mykid", "n": "_public_key_mod_", "e": "AQAB"}]}</static_jwks>
        </valid_jwks_validator>
    </token_processors>
</clickhouse>
```

**Using static_jwks_file:**
```xml
<clickhouse>
    <token_processors>
        <valid_jwks_file_validator>
            <type>jwt_static_jwks</type>
            <static_jwks_file>/etc/clickhouse-server/jwks.json</static_jwks_file>
        </valid_jwks_file_validator>
    </token_processors>
</clickhouse>
```

**Invalid Configuration Examples:**

**Both static_jwks and static_jwks_file specified:**
```xml
<clickhouse>
    <token_processors>
        <invalid_jwks_validator>
            <type>jwt_static_jwks</type>
            <static_jwks>{"keys": [{"kty": "RSA", "alg": "RS256", "kid": "mykid", "n": "_public_key_mod_", "e": "AQAB"}]}</static_jwks>
            <static_jwks_file>/etc/clickhouse-server/jwks.json</static_jwks_file>
            <!-- Both specified - will be rejected -->
        </invalid_jwks_validator>
    </token_processors>
</clickhouse>
```

**Neither static_jwks nor static_jwks_file specified:**
```xml
<clickhouse>
    <token_processors>
        <invalid_jwks_validator>
            <type>jwt_static_jwks</type>
            <!-- Neither specified - will be rejected -->
        </invalid_jwks_validator>
    </token_processors>
</clickhouse>
```

**Unsupported algorithm in JWKS:**
```xml
<clickhouse>
    <token_processors>
        <invalid_jwks_validator>
            <type>jwt_static_jwks</type>
            <static_jwks>{"keys": [{"kty": "RSA", "alg": "HS256", "kid": "mykid", "n": "_public_key_mod_", "e": "AQAB"}]}</static_jwks>
            <!-- HS256 not supported for JWKS - will be rejected -->
        </invalid_jwks_validator>
    </token_processors>
</clickhouse>
```

### Static JWKS Algorithm Support

#### RQ.SRS-042.OAuth.StaticJWKS.Algorithms
version: 1.0

[ClickHouse] SHALL support RS* and ES* family algorithms for JWKS-based validation (`jwt_static_jwks` and `jwt_dynamic_jwks`):

| RSA   | ECDSA  |
|-------|--------|
| RS256 | ES256  |
| RS384 | ES384  |
| RS512 | ES512  |
|       | ES256K |

[ClickHouse] SHALL reject JWKS entries with unsupported algorithms (e.g. HS* family).

**Supported Algorithm Examples:**

**RS256:**
```json
{
    "keys": [
        {
            "kty": "RSA",
            "alg": "RS256",
            "kid": "rs256-key",
            "use": "sig",
            "n": "t6Q8P-vqQ9KpSWmo1-bqR6ySVRKcJEFNNXmWFQKPVTOw",
            "e": "AQAB"
        }
    ]
}
```

**RS384:**
```json
{
    "keys": [
        {
            "kty": "RSA",
            "alg": "RS384",
            "kid": "rs384-key",
            "use": "sig",
            "n": "another-modulus-value",
            "e": "AQAB"
        }
    ]
}
```

**RS512:**
```json
{
    "keys": [
        {
            "kty": "RSA",
            "alg": "RS512",
            "kid": "rs512-key",
            "use": "sig",
            "n": "third-modulus-value",
            "e": "AQAB"
        }
    ]
}
```

**Unsupported Algorithm Example (will be rejected):**
```json
{
    "keys": [
        {
            "kty": "RSA",
            "alg": "HS256",
            "kid": "hs256-key",
            "use": "sig",
            "n": "modulus-value",
            "e": "AQAB"
        }
    ]
}
```

## Remote JWKS

### Access Token Processors For Remote JWKS

#### RQ.SRS-042.OAuth.RemoteJWKS.AccessTokenProcessors
version: 1.0

[ClickHouse] SHALL support validating JWTs using a remote JSON Web Key Set (JWKS) fetched from a URI.

```xml
<clickhouse>
    <token_processors>
        <basic_auth_server>
          <type>jwt_dynamic_jwks</type>
          <jwks_uri>http://localhost:8000/.well-known/jwks.json</jwks_uri>
          <jwks_cache_lifetime>300</jwks_cache_lifetime>
        </basic_auth_server>
    </token_processors>
</clickhouse>
```

### Setting up Remote JWKS

#### RQ.SRS-042.OAuth.RemoteJWKS.Setup
version: 1.0

[ClickHouse] SHALL support custom JWKS setup for services that need to issue their own JWT tokens without using a full Identity Provider.

**Generate RSA Key Pair for JWT Signing:**

```bash
openssl genrsa -out jwt-private.pem 2048

openssl rsa -in jwt-private.pem -pubout -out jwt-public.pem
```

**Create JSON Web Key Set (JWKS) from Public Key:**

A JWKS is a JSON document that includes your public key parameters. For RSA it looks like:

```json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "my-key-id-1",
      "use": "sig",
      "alg": "RS256",
      "n": "<base64url-modulus>",
      "e": "AQAB"
    }
  ]
}
```

**Deploy JWKS to HTTPS Web Server:**

Drop `jwks.json` behind any HTTPS-capable web server (nginx, Caddy, even a tiny Flask/FastAPI app). Example path:

```
https://auth.example.com/.well-known/jwks.json
```

**Configure ClickHouse Token Processor:**

```xml
<clickhouse>
  <token_processors>
    <my_service>
      <type>jwt_dynamic_jwks</type>
      <jwks_uri>https://auth.example.com/.well-known/jwks.json</jwks_uri>
      <jwks_cache_lifetime>300</jwks_cache_lifetime>
      <!-- Optional: claims / verifier_leeway -->
    </my_service>
  </token_processors>
</clickhouse>
```

**Sign JWT Tokens with Private Key:**

Your token issuer must:

* Sign with the matching private key (e.g., RS256)
* Include the same `kid` in the JWT header as in your JWKS entry
* (Optional) Include any claims you plan to enforce via ClickHouse's claims check

**Important Notes:**

* `kid` must match the `kid` you'll put in the JWT header when you sign tokens
* `n` and `e` are the RSA public key params, base64url-encoded
* You can generate that JSON with a tiny script using cryptography/pyjwt, or any JWK tool
* The specifics aren't ClickHouse-specific; ClickHouse only needs the public JWKS
* `jwks_uri`, `jwks_cache_lifetime`, `claims`, and `verifier_leeway` are exactly the supported params

### Remote JWKS Configuration Parameters

#### RQ.SRS-042.OAuth.RemoteJWKS.Parameters.JwksUri
version: 1.0

[ClickHouse] SHALL support the `jwks_uri` parameter to specify the JWKS endpoint URI. This parameter SHALL be mandatory and SHALL point to a valid JWKS endpoint.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_remote_jwks_validator>
            <type>jwt_dynamic_jwks</type>
            <jwks_uri>https://auth.example.com/.well-known/jwks.json</jwks_uri>
            <jwks_cache_lifetime>300</jwks_cache_lifetime>
        </my_remote_jwks_validator>
    </token_processors>
</clickhouse>
```

**Common JWKS endpoint patterns:**
* `https://auth.example.com/.well-known/jwks.json`
* `https://login.microsoftonline.com/{tenant-id}/discovery/v2.0/keys`
* `https://keycloak.example.com/realms/{realm}/protocol/openid-connect/certs`

#### RQ.SRS-042.OAuth.RemoteJWKS.Parameters.JwksRefreshTimeout
version: 1.0

[ClickHouse] SHALL support the `jwks_cache_lifetime` parameter to specify the period for resending requests to refresh the JWKS. This parameter SHALL be optional with a default value of 300 seconds.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_remote_jwks_validator>
            <type>jwt_dynamic_jwks</type>
            <jwks_uri>https://auth.example.com/.well-known/jwks.json</jwks_uri>
            <jwks_cache_lifetime>600</jwks_cache_lifetime>
        </my_remote_jwks_validator>
    </token_processors>
</clickhouse>
```

In this example, the JWKS will be refreshed every 10 minutes (600,000 milliseconds) instead of the default 5 minutes.

#### RQ.SRS-042.OAuth.RemoteJWKS.Parameters.Claims
version: 1.0

[ClickHouse] SHALL support the `claims` parameter as a string containing a JSON object that should be contained in the token payload. If this parameter is defined, tokens without corresponding payload SHALL be considered invalid. This parameter SHALL be optional.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_remote_jwks_validator>
            <type>jwt_dynamic_jwks</type>
            <jwks_uri>https://auth.example.com/.well-known/jwks.json</jwks_uri>
            <claims>{"iss": "https://auth.example.com", "aud": "clickhouse-app", "azp": "clickhouse-client"}</claims>
        </my_remote_jwks_validator>
    </token_processors>
</clickhouse>
```

In this example, tokens must contain the specified `iss` (issuer), `aud` (audience), and `azp` (authorized party) claims to be considered valid.

#### RQ.SRS-042.OAuth.RemoteJWKS.Parameters.VerifierLeeway
version: 1.0

[ClickHouse] SHALL support the `verifier_leeway` parameter to specify clock skew tolerance in seconds. This parameter SHALL be useful for handling small differences in system clocks between ClickHouse and the token issuer. This parameter SHALL be optional.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_remote_jwks_validator>
            <type>jwt_dynamic_jwks</type>
            <jwks_uri>https://auth.example.com/.well-known/jwks.json</jwks_uri>
            <verifier_leeway>60</verifier_leeway>
        </my_remote_jwks_validator>
    </token_processors>
</clickhouse>
```

In this example, a 60-second clock skew tolerance is allowed, providing more flexibility for environments with larger clock synchronization issues.

### Remote JWKS Configuration Validation

#### RQ.SRS-042.OAuth.RemoteJWKS.Configuration.Validation
version: 1.0

[ClickHouse] SHALL validate remote JWKS configuration as follows:

* `jwks_uri` parameter SHALL be mandatory and SHALL contain a valid URI
* The URI SHALL be accessible and return valid JWKS content
* If `jwks_cache_lifetime` is specified, it SHALL be a positive integer value
* [ClickHouse] SHALL validate the JWKS content format when fetched from the URI

**Valid Configuration Examples:**

**Basic configuration:**
```xml
<clickhouse>
    <token_processors>
        <valid_remote_jwks>
            <type>jwt_dynamic_jwks</type>
            <jwks_uri>https://auth.example.com/.well-known/jwks.json</jwks_uri>
        </valid_remote_jwks>
    </token_processors>
</clickhouse>
```

**With all optional parameters:**
```xml
<clickhouse>
    <token_processors>
        <complete_remote_jwks>
            <type>jwt_dynamic_jwks</type>
            <jwks_uri>https://auth.example.com/.well-known/jwks.json</jwks_uri>
            <jwks_cache_lifetime>600</jwks_cache_lifetime>
            <claims>{"iss": "https://auth.example.com"}</claims>
            <verifier_leeway>30</verifier_leeway>
        </complete_remote_jwks>
    </token_processors>
</clickhouse>
```

**Invalid Configuration Examples:**

**Missing jwks_uri:**
```xml
<clickhouse>
    <token_processors>
        <invalid_remote_jwks>
            <type>jwt_dynamic_jwks</type>
            <!-- Missing jwks_uri - will be rejected -->
            <jwks_cache_lifetime>300</jwks_cache_lifetime>
        </invalid_remote_jwks>
    </token_processors>
</clickhouse>
```

**Invalid jwks_uri:**
```xml
<clickhouse>
    <token_processors>
        <invalid_remote_jwks>
            <type>jwt_dynamic_jwks</type>
            <jwks_uri>not-a-valid-uri</jwks_uri>
            <!-- Invalid URI format - will be rejected -->
        </invalid_remote_jwks>
    </token_processors>
</clickhouse>
```

**Negative refresh timeout:**
```xml
<clickhouse>
    <token_processors>
        <invalid_remote_jwks>
            <type>jwt_dynamic_jwks</type>
            <jwks_uri>https://auth.example.com/.well-known/jwks.json</jwks_uri>
            <jwks_cache_lifetime>-1000</jwks_cache_lifetime>
            <!-- Negative value - will be rejected -->
        </invalid_remote_jwks>
    </token_processors>
</clickhouse>
```

### Remote JWKS Network Handling

#### RQ.SRS-042.OAuth.RemoteJWKS.Network.Timeout
version: 1.0

[ClickHouse] SHALL implement appropriate network timeouts when fetching JWKS from remote endpoints to prevent hanging requests.

**Example timeout scenarios:**
* Connection timeout: 10 seconds
* Read timeout: 30 seconds
* Total request timeout: 60 seconds

**Behavior:**
* If a JWKS fetch exceeds the timeout, [ClickHouse] SHALL log an error and continue using cached JWKS if available
* If no cached JWKS is available, authentication SHALL be rejected until the endpoint becomes accessible

#### RQ.SRS-042.OAuth.RemoteJWKS.Network.Retry
version: 1.0

[ClickHouse] SHALL implement retry logic for failed JWKS fetch attempts with exponential backoff to handle temporary network issues.

**Retry behavior:**
* Initial retry delay: 1 second
* Maximum retry delay: 60 seconds
* Maximum retry attempts: 3
* Exponential backoff: delay = min(initial_delay * 2^attempt, max_delay)

**Example retry sequence:**
1. First attempt fails → wait 1 second
2. Second attempt fails → wait 2 seconds  
3. Third attempt fails → wait 4 seconds
4. If all attempts fail, use cached JWKS or reject authentication

#### RQ.SRS-042.OAuth.RemoteJWKS.Network.Cache
version: 1.0

[ClickHouse] SHALL cache the fetched JWKS content for the duration specified by `jwks_cache_lifetime` to reduce network requests and improve performance.

**Caching behavior:**
* JWKS content SHALL be cached for the duration of `jwks_cache_lifetime`
* Cache SHALL be shared across all token validation requests
* Cache SHALL be refreshed in the background when the timeout expires
* If refresh fails, the old cached content SHALL continue to be used

**Example caching timeline:**
```
Time 0: Fetch JWKS from https://auth.example.com/.well-known/jwks.json
Time 0-300s: Use cached JWKS for all token validations
Time 300s: Background refresh attempt
Time 300s+: Use updated JWKS if refresh succeeded, or continue with old cache if failed
```

### Remote JWKS Error Handling

#### RQ.SRS-042.OAuth.RemoteJWKS.ErrorHandling.NetworkFailure
version: 1.0

[ClickHouse] SHALL handle network failures when fetching JWKS gracefully. If the JWKS endpoint is unreachable, [ClickHouse] SHALL use cached JWKS if available, or reject authentication if no cached JWKS exists.

**Network failure scenarios:**
* DNS resolution failure
* Connection timeout
* HTTP 5xx server errors
* Network connectivity issues

**Example behavior:**
```
Scenario: JWKS endpoint https://auth.example.com/.well-known/jwks.json is down

1. First token validation: Use cached JWKS (if available)
2. Subsequent validations: Continue using cached JWKS
3. Background refresh attempts: Fail silently, keep using cache
4. If no cache exists: Reject all authentication attempts
5. When endpoint recovers: Resume normal operation
```

#### RQ.SRS-042.OAuth.RemoteJWKS.ErrorHandling.InvalidResponse
version: 1.0

[ClickHouse] SHALL reject authentication attempts if the remote JWKS endpoint returns invalid or malformed JSON content.

**Invalid response scenarios:**
* Non-JSON content (HTML error pages, plain text)
* Malformed JSON syntax
* Missing required JWKS fields (`keys` array)
* Invalid key format within JWKS

**Example invalid responses:**

**HTML error page:**
```html
<!DOCTYPE html>
<html>
<head><title>500 Internal Server Error</title></head>
<body>Internal Server Error</body>
</html>
```

**Malformed JSON:**

```json
{
    "keys": [
        {
            "kty": "RSA",
            "alg": "RS256",
            "kid": "my-key",
            "n": "modulus",
            "e": "AQAB"
        }
    ]
```

Closing brace is missing, making it invalid JSON.

**Missing keys array:**
```json
{
    "error": "not_found",
    "error_description": "JWKS not available"
}
```

**Behavior:**
* [ClickHouse] SHALL log the invalid response for debugging
* Authentication SHALL be rejected for all tokens
* Cached JWKS SHALL not be used if the current response is invalid

#### RQ.SRS-042.OAuth.RemoteJWKS.ErrorHandling.ExpiredCache
version: 1.0

[ClickHouse] SHALL attempt to refresh the JWKS cache when it expires. If the refresh fails, [ClickHouse] SHALL reject future authentication attempts.

**Cache expiration behavior:**
* When cache expires, [ClickHouse] SHALL attempt to fetch fresh JWKS
* If fetch succeeds: Use new JWKS immediately
* If fetch fails: Reject all authentication attempts

**Example timeline:**
```
Time 0: JWKS cached successfully
Time 300s: Cache expires, refresh attempt fails
Time 300+: Reject authentication if refresh still fails
```

**Graceful degradation:**
* This allows for temporary network issues without immediate service disruption
* Provides time for administrators to resolve connectivity problems
* Prevents indefinite use of potentially outdated keys

## Token Processor

### Common Configuration Parameters

#### RQ.SRS-042.OAuth.Common.Parameters.CacheLifetime
version: 1.0

[ClickHouse] SHALL support the `token_cache_lifetime` parameter for all token processor types. This parameter SHALL specify the maximum lifetime of cached tokens in seconds. This parameter SHALL be optional with a default value of 3600 seconds.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_token_processor>
            <type>azure</type>
            <token_cache_lifetime>1800</token_cache_lifetime>
        </my_token_processor>
    </token_processors>
</clickhouse>
```

In this example, tokens will be cached for 30 minutes (1800 seconds) instead of the default 1 hour.

#### RQ.SRS-042.OAuth.Common.Parameters.UsernameClaim
version: 1.0

[ClickHouse] SHALL support the `username_claim` parameter for all token processor types. This parameter SHALL specify the name of the claim (field) that will be treated as the ClickHouse username. This parameter SHALL be optional with a default value of "sub".

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_token_processor>
            <type>azure</type>
            <username_claim>preferred_username</username_claim>
        </my_token_processor>
    </token_processors>
</clickhouse>
```

In this example, the `preferred_username` claim from the token will be used as the ClickHouse username instead of the default `sub` claim.

**Common username claim values:**
* `sub` (default) - Subject identifier
* `preferred_username` - User's preferred username
* `email` - User's email address
* `upn` - User Principal Name (Azure AD)
* `name` - User's display name

#### RQ.SRS-042.OAuth.Common.Parameters.GroupsClaim
version: 1.0

[ClickHouse] SHALL support the `groups_claim` parameter for all token processor types. This parameter SHALL specify the name of the claim (field) that contains the list of groups the user belongs to. This claim SHALL be looked up in the token itself (for valid JWTs) or in the response from `/userinfo` (for Non-JWTs). This parameter SHALL be optional with a default value of "groups".

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_token_processor>
            <type>azure</type>
            <groups_claim>roles</groups_claim>
        </my_token_processor>
    </token_processors>
</clickhouse>
```

In this example, the `roles` claim from the token will be used to determine user groups instead of the default `groups` claim.

**Common groups claim values:**
* `groups` (default) - Standard groups claim
* `roles` - User roles
* `app_roles` - Application-specific roles
* `resource_access` - Resource access permissions
* `wids` - Windows Identity Foundation claims (Azure AD)

#### RQ.SRS-042.OAuth.Common.Parameters.ExpectedIssuer
version: 1.0

[ClickHouse] SHALL support the `expected_issuer` parameter for JWT-based token processor types (`jwt_static_key`, `jwt_static_jwks`, `jwt_dynamic_jwks`, `openid`). This parameter SHALL specify the expected value of the `iss` (issuer) claim in the JWT. If specified, tokens with a different issuer SHALL be rejected. This parameter SHALL be optional.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_token_processor>
            <type>jwt_dynamic_jwks</type>
            <jwks_uri>https://auth.example.com/.well-known/jwks.json</jwks_uri>
            <expected_issuer>https://auth.example.com</expected_issuer>
        </my_token_processor>
    </token_processors>
</clickhouse>
```

#### RQ.SRS-042.OAuth.Common.Parameters.ExpectedAudience
version: 1.0

[ClickHouse] SHALL support the `expected_audience` parameter for JWT-based token processor types (`jwt_static_key`, `jwt_static_jwks`, `jwt_dynamic_jwks`, `openid`). This parameter SHALL specify the expected value of the `aud` (audience) claim in the JWT. If specified, tokens with a different audience SHALL be rejected. This parameter SHALL be optional.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_token_processor>
            <type>jwt_dynamic_jwks</type>
            <jwks_uri>https://auth.example.com/.well-known/jwks.json</jwks_uri>
            <expected_audience>clickhouse-app</expected_audience>
        </my_token_processor>
    </token_processors>
</clickhouse>
```

#### RQ.SRS-042.OAuth.Common.Parameters.AllowNoExpiration
version: 1.0

[ClickHouse] SHALL support the `allow_no_expiration` parameter for all JWT-based token processor types. If `true`, tokens without the `exp` (expiration) claim SHALL be accepted. Otherwise they SHALL be rejected. This parameter SHALL be optional with a default value of `false`.

**Example:**
```xml
<clickhouse>
    <token_processors>
        <my_token_processor>
            <type>jwt_static_key</type>
            <algo>HS256</algo>
            <static_key>my_secret</static_key>
            <allow_no_expiration>true</allow_no_expiration>
        </my_token_processor>
    </token_processors>
</clickhouse>
```

#### RQ.SRS-042.OAuth.Common.Parameters.Unfiltered
version: 1.0

[ClickHouse] SHALL reject a configuration inside `token_processors` that contains all possible parameters.

For example,

```xml
<clickhouse>
    <token_processors>
        <madness>
          <algo>HS256</algo>
          <static_key>my_static_secret</static_key>
          <static_jwks>{"keys": [{"kty": "RSA", "alg": "RS256", "kid": "mykid", "n": "_public_key_mod_", "e": "AQAB"}]}</static_jwks>
          <jwks_uri>http://localhost:8000/.well-known/jwks.json</jwks_uri>
          <jwks_cache_lifetime>300</jwks_cache_lifetime>
          <type>openid</type>
          <token_cache_lifetime>600</token_cache_lifetime>
          <username_claim>sub</username_claim>
          <groups_claim>groups</groups_claim>
          <expected_issuer>https://auth.example.com</expected_issuer>
          <expected_audience>clickhouse-app</expected_audience>
          <allow_no_expiration>true</allow_no_expiration>
          <configuration_endpoint></configuration_endpoint>
          <userinfo_endpoint></userinfo_endpoint>
          <token_introspection_endpoint></token_introspection_endpoint>
        </madness>
    </token_processors>
</clickhouse>
```

### Token Cache Behavior

#### RQ.SRS-042.OAuth.Common.Cache.Behavior
version: 1.0

[ClickHouse] SHALL implement token caching behavior as follows:

* Tokens SHALL be cached internally for no longer than `token_cache_lifetime` seconds
* If a token expires sooner than `token_cache_lifetime`, the cache entry SHALL only be valid while the token is valid
* If a token lifetime is longer than `token_cache_lifetime`, the cache entry SHALL be valid for `token_cache_lifetime`
* Caching SHALL reduce the number of requests to Identity Providers

**Example caching scenarios:**

**Scenario 1: Token expires before token_cache_lifetime**
```
Token expiration: 30 minutes
Cache lifetime: 60 minutes
Result: Token cached for 30 minutes (until token expires)
```

**Scenario 2: Token expires after token_cache_lifetime**
```
Token expiration: 120 minutes
Cache lifetime: 60 minutes
Result: Token cached for 60 minutes (token_cache_lifetime limit)
```

**Scenario 3: Cache disabled**
```
Cache lifetime: 0
Result: No caching, validate token on every request
```

**Configuration example:**
```xml
<clickhouse>
    <token_processors>
        <my_processor>
            <type>azure</type>
            <token_cache_lifetime>1800</token_cache_lifetime>
        </my_processor>
    </token_processors>
</clickhouse>
```

**Cache behavior timeline:**
```
Time 0: Token received and validated
Time 0-1800s: Token cached, no validation requests to IdP
Time 1800s: Cache expires, next request triggers validation
Time 1800s+: New token cached for next 1800 seconds
```

### Configuration Validation

#### RQ.SRS-042.OAuth.Common.Configuration.Validation
version: 1.0

[ClickHouse] SHALL validate token processor configurations as follows:

* At least one token processor SHALL be defined in the `token_processors` section
* Each token processor SHALL have a unique name
* Required parameters for each processor type SHALL be present and valid
* [ClickHouse] SHALL reject invalid configurations and log appropriate error messages

**Valid Configuration Examples:**

**Multiple token processors:**
```xml
<clickhouse>
    <token_processors>
        <azure_processor>
            <type>azure</type>
        </azure_processor>
        <keycloak_processor>
            <type>openid</type>
            <userinfo_endpoint>https://keycloak.example.com/userinfo</userinfo_endpoint>
            <token_introspection_endpoint>https://keycloak.example.com/introspect</token_introspection_endpoint>
        </keycloak_processor>
        <static_key_processor>
            <type>jwt_static_key</type>
            <algo>HS256</algo>
            <static_key>my-secret-key</static_key>
        </static_key_processor>
    </token_processors>
</clickhouse>
```

**Invalid Configuration Examples:**

**No token processors defined:**
```xml
<clickhouse>
    <token_processors>
        <!-- Empty section - will be rejected -->
    </token_processors>
</clickhouse>
```

**No token processors defined:**
```xml
<clickhouse>
    <token_processors>
        <algo>None</algo>
        <!-- `type` is not specified - will be rejected -->
    </token_processors>
</clickhouse>
```

**Duplicate processor identifiers:**
```xml
<clickhouse>
    <token_processors>
        <my_processor>
            <type>azure</type>
        </my_processor>
        <my_processor>
            <type>azure</type>
            <!-- Duplicate identifier - will be rejected -->
        </my_processor>
    </token_processors>
</clickhouse>
```

**Error handling:**
* [ClickHouse] SHALL log detailed error messages for configuration validation failures
* [ClickHouse] SHALL refuse to start if any token processor configuration is invalid
* Error messages SHALL include the specific parameter and reason for validation failure

## ClickHouse Actions After Token Validation

### Incorrect Requests to ClickHouse

#### RQ.SRS-042.OAuth.Authentication.IncorrectRequests.Header.Alg
version: 1.0

[ClickHouse] SHALL reject requests that include an Authorization header with an `alg` value that is not supported by [ClickHouse].

#### RQ.SRS-042.OAuth.Authentication.IncorrectRequests.Header.Typ
version: 1.0

[ClickHouse] SHALL reject requests that include an Authorization header with a `typ` value that is not supported by [ClickHouse].

#### RQ.SRS-042.OAuth.Authentication.IncorrectRequests.Header.Signature
version: 1.0

[ClickHouse] SHALL reject requests that include an Authorization header with a JWT token that has an invalid signature.

#### RQ.SRS-042.OAuth.Authentication.IncorrectRequests.Body.Sub
version: 1.0

[ClickHouse] SHALL reject requests that include an Authorization header with a `sub` value that does not match any user in [ClickHouse].

#### RQ.SRS-042.OAuth.Authentication.IncorrectRequests.Body.Aud
version: 1.0

[ClickHouse] SHALL reject requests that include an Authorization header with an `aud` value that does not match the expected audience for the JWT token.

#### RQ.SRS-042.OAuth.Authentication.IncorrectRequests.Body.Exp
version: 1.0

[ClickHouse] SHALL reject requests that include an Authorization header with an `exp` value that indicates the token has expired.

### Token Handling

#### RQ.SRS-042.OAuth.Authentication.TokenHandling.Incorrect
version: 1.0

[ClickHouse] SHALL reject JWT tokens that are malformed, have an invalid signature, or do not conform to the expected structure.

#### RQ.SRS-042.OAuth.Authentication.TokenHandling.EmptyString
version: 1.0

[ClickHouse] SHALL reject empty string values in the Authorization header or any other part of the request that expects a JWT token. An empty string is not a valid JWT and SHALL not be accepted.

### Caching

#### RQ.SRS-042.OAuth.Authentication.Caching
version: 1.0

[ClickHouse] SHALL cache the provided valid access token token for a configurable period of time to reduce the load on the Identity Provider. The cache lifetime SHALL be defined in the `token_processors` configuration.

For example,

```xml
<clickhouse>
    <token_processors>
        <azuure>
            <type>azure</type>
            <token_cache_lifetime>60</token_cache_lifetime>
        </azuure>
    </token_processors>
    <user_directories>
        <token>
            <processor>azuure</processor>
            <common_roles>
                <token_test_role_1 />
            </common_roles>
        </token>
    </user_directories>
</clickhouse>
```

In this case the cache will be valid for 60 seconds.

#### Disable Caching

##### RQ.SRS-042.OAuth.Authentication.Caching.CacheEviction.NoCache
version: 1.0

If the value of `token_cache_lifetime` is `0` in the `token_processors` configuration, [ClickHouse] SHALL not cache the tokens and SHALL validate each token on every request.

#### Cache Lifetime

##### RQ.SRS-042.OAuth.Authentication.Caching.CacheEviction.CacheLifetime
version: 1.0

[ClickHouse] SHALL evict cached tokens after the `token_cache_lifetime` period defined in the `token_processors` configuration. If the cache was evicted, [ClickHouse] SHALL cache the new token provided by user for the next requests.

#### Cache Eviction Policy

##### RQ.SRS-042.OAuth.Authentication.Caching.TokensPerUser
version: 1.0

[ClickHouse] SHALL store no more than one cache entry for each external user.

##### RQ.SRS-042.OAuth.Authentication.Caching.CacheEntryRefresh
version: 1.0

[ClickHouse] SHALL remove an existing cache entry for a user if the user successfully authenticated using another token. Old cache entry SHALL be removed even if old token / cache entry is still valid.

##### RQ.SRS-042.OAuth.Authentication.Caching.LazyCleanup
version: 1.0

[ClickHouse] SHALL NOT automatically remove expired cache entries. Cache entry will only be refreshed on user's next successful authentication.

### Authentication and Login

#### RQ.SRS-042.OAuth.Authentication.Actions.Authentication
version: 1.0

[ClickHouse] SHALL allow a [ClickHouse] user to log in directly using an `OAuth` access token via `HTTP` or `TCP` connection.

For example,

```bash
curl 'http://localhost:8080/?' Client
 -H 'Authorization: Bearer <TOKEN>' Client
 -H 'Content type: text/plain;charset=UTF-8' Client
 --data-raw 'SELECT current_user()'
```

#### RQ.SRS-042.OAuth.Authentication.Actions.Authentication.Client
version: 1.0

[ClickHouse] SHALL allow a [ClickHouse] user to log in directly using an access token via the `clickhouse client --jwt <token>` command.

## Client-Side OAuth Login

`clickhouse-client` SHALL support OAuth 2.0 login flows via the `--login` option, allowing users to authenticate against an OpenID Connect identity provider (such as Keycloak, Auth0, Google, or Microsoft Entra ID) without supplying a static `--jwt` token. Two flow modes SHALL be supported:

- `--login=browser` — Authorization Code + PKCE flow ([RFC 7636](https://datatracker.ietf.org/doc/html/rfc7636)). The client opens the user's default browser, runs an ephemeral loopback HTTP server to receive the redirect, and exchanges the authorization code for an access token plus an optional refresh token.
- `--login=device` — Device Authorization Grant flow ([RFC 8628](https://datatracker.ietf.org/doc/html/rfc8628)). The client prints a verification URL and a short user code to stderr, then polls the token endpoint until the user approves the request on a separate device.

Bare `--login` (without `=<mode>`) SHALL trigger ClickHouse Cloud auto-login: when the target hostname is a `*.clickhouse.cloud` endpoint, the client SHALL fetch the OAuth parameters from the cloud endpoint metadata; otherwise the user MUST supply explicit `--oauth-url`, `--oauth-client-id`, and `--oauth-audience` flags (or the equivalent fields in `~/.clickhouse-client/config.xml`).

### Argument Validation

#### RQ.SRS-042.OAuth.Client.Login.Mode
version: 1.0

`clickhouse-client` SHALL accept only the following values for `--login=<mode>`:

- the empty string (bare `--login`) — cloud auto-login;
- exactly `browser` — Authorization Code + PKCE flow;
- exactly `device` — Device Authorization Grant flow.

Matching SHALL be case-sensitive: values such as `BROWSER`, `Browser`, `DEVICE`, or `Device` SHALL be rejected like any unknown mode.

Any other value SHALL be rejected with a `BAD_ARGUMENTS` error before any network traffic is initiated. The error message SHALL indicate that the mode must be `browser` or `device` and SHALL name the offending value.

#### RQ.SRS-042.OAuth.Client.Login.Conflict.User
version: 1.0

`clickhouse-client` SHALL reject the combination of `--login` and `--user` with a `BAD_ARGUMENTS` error. The two options identify the user via mutually exclusive mechanisms (interactive OAuth flow vs. an explicit username) and SHALL NOT both be specified on the same invocation.

#### RQ.SRS-042.OAuth.Client.Login.Conflict.JWT
version: 1.0

`clickhouse-client` SHALL reject the combination of `--login` and `--jwt` with a `BAD_ARGUMENTS` error. A JWT supplied via `--jwt` is a pre-issued bearer token, while `--login` initiates a fresh OAuth flow; allowing both would silently let the OAuth-issued token overwrite the user-supplied JWT.

#### RQ.SRS-042.OAuth.Client.Login.OAuthCredentials.RequiresLogin
version: 1.0

`clickhouse-client` SHALL reject `--oauth-credentials <path>` when it is not accompanied by `--login=browser` or `--login=device`. The credentials file is meaningful only for the custom-OIDC login modes; using it without `--login=*` SHALL produce a `BAD_ARGUMENTS` error.

### Credentials File

The `--oauth-credentials <path>` flag tells `clickhouse-client` where to find the OIDC provider
configuration needed to perform the `--login=browser` (Authorization Code + PKCE) or
`--login=device` (Device Authorization Grant) flow against a custom, non-Cloud identity provider.

It bundles the equivalent of the mainline ClickHouse `--oauth-url`, `--oauth-client-id`, and
`--oauth-audience` flags — plus `token_uri`, `device_authorization_uri`, and optionally
`client_secret` — into a single JSON file. The file format matches the "Download JSON" export
from the Google Cloud Console ("OAuth 2.0 Client IDs"), but works with any OIDC-compliant
provider (Keycloak, Azure AD, Google, Okta, etc.) as long as the URI fields point at the correct
endpoints.

When `--oauth-credentials` is omitted and `--login` targets a `*.clickhouse.cloud` host,
the client auto-detects the Cloud OAuth endpoints and no credentials file is required.
For all other hosts, the credentials file is mandatory.

**Typical usage — device-code flow against Keycloak:**

```bash
clickhouse-client \
  --host myserver \
  --login=device \
  --oauth-credentials ~/.clickhouse-client/oauth_client.json
```

**Typical usage — browser (Authorization Code + PKCE) flow:**

```bash
clickhouse-client \
  --host myserver \
  --login=browser \
  --oauth-credentials /etc/clickhouse-client/my_idp.json
```

The client reads the file, extracts the provider endpoints and client identity, then initiates
the chosen OAuth flow. On success, an `id_token` (or `access_token`, depending on the provider)
is used to authenticate subsequent queries. A `refresh_token`, if returned by the provider, is
cached on disk at `~/.clickhouse-client/oauth_cache.json` so that future sessions can
re-authenticate transparently without repeating the interactive login.

**Which fields are consumed by which flow:**

| Field                        | `--login=browser` | `--login=device` |
|------------------------------|:-----------------:|:-----------------:|
| `client_id`                  | required          | required          |
| `auth_uri`                   | required          | —                 |
| `token_uri`                  | required          | required          |
| `client_secret`              | optional          | optional          |
| `device_authorization_uri`   | —                 | required          |
| `issuer`                     | optional          | optional          |
| `redirect_uris`              | optional          | —                 |

#### RQ.SRS-042.OAuth.Client.Login.CredentialsFile.Format
version: 1.0

`clickhouse-client` SHALL read OAuth credentials from a JSON file in the format produced by the Google Cloud Console ("OAuth 2.0 Client IDs" → "Download JSON"):

```json
{
  "installed": {
    "client_id": "YOUR_CLIENT_ID",
    "client_secret": "YOUR_CLIENT_SECRET",
    "auth_uri": "https://idp.example.com/oauth2/auth",
    "token_uri": "https://idp.example.com/oauth2/token",
    "device_authorization_uri": "https://idp.example.com/oauth2/device",
    "issuer": "https://idp.example.com",
    "redirect_uris": ["http://127.0.0.1"]
  }
}
```

The top-level key SHALL be either `installed` (desktop/CLI public clients) or `web` (confidential clients). The required inner fields SHALL be `client_id`, `auth_uri`, and `token_uri`. The optional inner fields SHALL be `client_secret`, `device_authorization_uri`, `issuer`, and `redirect_uris`.

The default path SHALL be `~/.clickhouse-client/oauth_client.json`. The path MAY be overridden with `--oauth-credentials <path>`.

#### RQ.SRS-042.OAuth.Client.Login.CredentialsFile.Missing
version: 1.0

When the file referenced by `--oauth-credentials` does not exist, `clickhouse-client` SHALL fail with a clear, actionable error naming the missing path. The error SHALL be raised before any OAuth network traffic begins.

#### RQ.SRS-042.OAuth.Client.Login.CredentialsFile.Malformed
version: 1.0

When the file referenced by `--oauth-credentials` does not contain valid JSON (or contains JSON whose top-level structure is not an object with an `installed` or `web` key), `clickhouse-client` SHALL fail with a `BAD_ARGUMENTS` error and SHALL NOT crash, leak a low-level parser exception, or open a network connection.

#### RQ.SRS-042.OAuth.Client.Login.CredentialsFile.MissingClientId
version: 1.0

When the credentials JSON is structurally valid but is missing one of the required inner fields (`client_id`, `auth_uri`, `token_uri`), `clickhouse-client` SHALL fail with a `BAD_ARGUMENTS` error naming the missing field. The error SHALL be raised before any OAuth network traffic begins.

### Connection Block Segfault Resilience

#### RQ.SRS-042.OAuth.Client.Login.Connection.NoSegfault
version: 1.0

When `--login` (in any mode) is invoked together with `--connection <name>` and the connection's hostname comes from `<connections_credentials>` in `~/.clickhouse-client/config.xml` rather than from an explicit `--host` flag, `clickhouse-client` SHALL NOT crash with a segmentation fault, abort signal, or libc++ hardening trap before reaching the OAuth flow.

For example, the following invocation SHALL reach the OAuth flow without crashing even when no `--host` is supplied on the command line:

```bash
clickhouse client --connection my-server --login=device \
    --oauth-credentials ~/.clickhouse-client/oauth_client.json \
    --query 'SELECT 1'
```

#### RQ.SRS-042.OAuth.Client.Login.Connection.HostFallback
version: 1.0

When `--login` is invoked and `hosts_and_ports` is empty (i.e. no `--host` was supplied), `clickhouse-client` SHALL fall back to the hostname stored in the client configuration (resolved from `--connection`, `<host>` in the config file, or the `CLICKHOUSE_HOST` environment variable). Behaviour with explicit `--host` SHALL be unchanged.

### Device Flow

#### RQ.SRS-042.OAuth.Client.Login.DeviceFlow.Authentication
version: 1.0

When invoked with `--login=device`, `clickhouse-client` SHALL:

1. Initiate a device-authorization request against the configured `device_authorization_uri`.
2. Print the `verification_uri` (or `verification_uri_complete`) and `user_code` from the device-endpoint response to standard error.
3. Poll the configured `token_uri` for a token at the cadence dictated by the `interval` field of the device-endpoint response, applying RFC 8628 §3.5 `slow_down` back-off when requested.
4. Stop polling once an `id_token` (or `access_token`) is returned and use it to authenticate the subsequent ClickHouse query.
5. Stop polling and exit cleanly with an authentication error when the `expires_in` deadline elapses without user approval.

#### RQ.SRS-042.OAuth.Client.Login.DeviceFlow.NonJSONResponse
version: 1.0

When the token endpoint returns a non-JSON body (for example, an HTML error page from a misconfigured proxy or an empty body on a transient TCP/TLS failure) during device-flow polling, `clickhouse-client` SHALL treat the response as a transient error, continue polling at the next interval, and SHALL NOT abort the device flow with a `std::bad_cast` or other low-level parser exception.

The device flow SHALL still terminate cleanly when the `expires_in` deadline elapses; the resulting error SHALL be a recognisable authentication failure and SHALL NOT include a stack trace.

#### RQ.SRS-042.OAuth.Client.Login.DeviceFlow.UnreachableEndpoint
version: 1.0

When the configured `token_uri` or `device_authorization_uri` is unreachable (DNS failure, connection refused, HTTP 404), `clickhouse-client` SHALL fail with a clear network or authentication error and SHALL NOT crash.

#### RQ.SRS-042.OAuth.Client.Login.DeviceFlow.ConfidentialClient
version: 1.0

When the configured `client_id` refers to a confidential OAuth client (one whose identity provider requires `client_secret` authentication on the device-authorization and token endpoints), `clickhouse-client` SHALL:

1. Submit the configured `client_secret` to both the `device_authorization_uri` and the `token_uri` so that the identity provider can authenticate the client. With a correct `client_secret`, the device flow SHALL complete successfully (issue a `user_code`, accept user approval, and obtain an `id_token` / `access_token`) and the subsequent ClickHouse query SHALL be authenticated.
2. When the configured `client_secret` is missing, empty, or does not match the value registered at the identity provider, surface the resulting OAuth error (typically `invalid_client` / HTTP 401) to the user, exit with a non-zero status, and SHALL NOT crash, leak a stack trace, or silently fall through into an indefinite polling loop.

### Browser Flow

#### RQ.SRS-042.OAuth.Client.Login.BrowserFlow.Authentication
version: 1.0

When invoked with `--login=browser`, `clickhouse-client` SHALL:

1. Generate a 128-bit random `state` value and a PKCE `code_verifier`/`code_challenge` pair as defined by [RFC 7636](https://datatracker.ietf.org/doc/html/rfc7636).
2. Bind a loopback HTTP server on `127.0.0.1` to receive the redirect; the listening port MAY be either kernel-assigned (RFC 8252 §7.3) or pinned via `--oauth-callback-port` / `<oauth-callback-port>`.
3. Open the user's default browser at the configured `auth_uri` with the appropriate query parameters (`response_type=code`, `client_id`, `redirect_uri`, `scope`, `state`, `code_challenge`, `code_challenge_method=S256`).
4. Wait for a request matching `GET /callback?code=<code>&state=<state>`; reject any request whose `state` does not match the generated value.
5. Exchange the authorization code for tokens at the configured `token_uri` using the `code_verifier`.
6. Use the resulting `id_token` (or `access_token`) to authenticate the subsequent ClickHouse query.

If the browser callback is not received within the configured timeout, `clickhouse-client` SHALL exit with a clear timeout error.

### Refresh Token Cache

#### RQ.SRS-042.OAuth.Client.Login.Cache.Reuse
version: 1.0

After a successful OAuth login, `clickhouse-client` SHALL persist the issued refresh token to `~/.clickhouse-client/oauth_cache.json`. On subsequent invocations with the same `client_id`, the client SHALL attempt to obtain a fresh `id_token` via the `refresh_token` grant before falling back to the interactive browser or device flow.

When the cached refresh token is rejected by the identity provider (e.g. `invalid_grant`), `clickhouse-client` SHALL fall back to the interactive flow without crashing.

#### RQ.SRS-042.OAuth.Client.Login.Cache.FilePermissions
version: 1.0

`~/.clickhouse-client/oauth_cache.json` SHALL be created with file mode `0600` (owner read/write only). Refresh tokens are bearer credentials, and a wider permission mask SHALL NOT be used at any point during the read–modify–write cycle.

#### RQ.SRS-042.OAuth.Client.Login.Cache.CorruptedIgnored
version: 1.0

When `~/.clickhouse-client/oauth_cache.json` cannot be parsed as JSON (corruption, truncated write, foreign content), `clickhouse-client` SHALL emit a single warning to standard error, ignore the cached entry, and proceed to the interactive login flow. The client SHALL NOT crash, refuse to start, or delete the existing cache file silently.

### Cloud Auto-Login

#### RQ.SRS-042.OAuth.Client.Login.Cloud.AutoLogin
version: 1.0

When `clickhouse-client` is invoked with bare `--login` (no `=<mode>`) and the target hostname is a `*.clickhouse.cloud` endpoint, the client SHALL automatically resolve the OAuth provider parameters from the ClickHouse Cloud endpoint metadata and run the appropriate flow without requiring the user to supply `--oauth-url`, `--oauth-client-id`, `--oauth-audience`, or `--oauth-credentials`.

#### RQ.SRS-042.OAuth.Client.Login.Cloud.NonCloudHost
version: 1.0

When `clickhouse-client` is invoked with bare `--login` (no `=<mode>`) and the target hostname is NOT a `*.clickhouse.cloud` endpoint, the client SHALL require explicit OAuth parameters (via `--oauth-url`, `--oauth-client-id`, `--oauth-audience` on the CLI, or the equivalent fields in the connection block). When these parameters are absent the client SHALL fail with a clear error and SHALL NOT silently fall through to non-OAuth authentication.

### Connection Block OAuth Configuration

#### RQ.SRS-042.OAuth.Client.Login.ConnectionBlock.OAuthFields
version: 1.0

`clickhouse-client` SHALL read OAuth configuration from `<connections_credentials>/<connection>` blocks in `~/.clickhouse-client/config.xml`, with the following fields:

| XML field | Equivalent CLI flag |
| --- | --- |
| `<login>` | `--login=browser\|device\|""` |
| `<oauth-url>` | `--oauth-url` |
| `<oauth-client-id>` | `--oauth-client-id` |
| `<oauth-audience>` | `--oauth-audience` |
| `<oauth-client-secret>` | `--oauth-client-secret` |
| `<oauth-callback-port>` | `--oauth-callback-port` |

For example,

```xml
<clickhouse>
    <connections_credentials>
        <connection>
            <name>my-server</name>
            <hostname>db.example.com</hostname>
            <port>9440</port>
            <secure>1</secure>
            <login>browser</login>
            <oauth-url>https://idp.example.com</oauth-url>
            <oauth-client-id>my-client-id</oauth-client-id>
            <oauth-audience>https://db.example.com</oauth-audience>
            <oauth-callback-port>49152</oauth-callback-port>
        </connection>
    </connections_credentials>
</clickhouse>
```

When `<oauth-url>` is set, `clickhouse-client` SHALL discover `authorization_endpoint`, `token_endpoint`, and `device_authorization_endpoint` automatically from the OIDC discovery document at `<oauth-url>/.well-known/openid-configuration`.

#### RQ.SRS-042.OAuth.Client.Login.ConnectionBlock.CLIOverride
version: 1.0

When the same OAuth field is specified in both the connection block and on the command line, the command-line value SHALL take precedence. This applies to every `--oauth-*` flag listed above.

#### RQ.SRS-042.OAuth.Client.Login.ConnectionBlock.InvalidCallbackPort
version: 1.0

When `<oauth-callback-port>` (or `--oauth-callback-port`) is set to a value outside the valid TCP port range `[0, 65535]`, `clickhouse-client` SHALL fail with a clear configuration error before attempting to bind the loopback callback socket. The value `0` SHALL be accepted and SHALL mean "ask the kernel for an ephemeral port" per RFC 8252 §7.3.

## SQL-Declared JWT Users

JWT-authenticated users can be declared via SQL using the `CREATE USER ... IDENTIFIED WITH jwt` statement. This provides the same processor-pinning and per-user claims enforcement that was previously only available through `users.xml`, but through standard SQL DDL.

### CREATE USER with JWT Authentication

The `IDENTIFIED WITH jwt` clause accepts two optional sub-clauses: `PROCESSOR` and `CLAIMS`. When neither is specified, the user is unpinned and any configured token processor can authenticate them.

```sql
-- Bare JWT user (unpinned, no claims requirement)
CREATE USER my_user IDENTIFIED WITH jwt

-- Pinned to a specific processor
CREATE USER my_user IDENTIFIED WITH jwt PROCESSOR 'keycloak'

-- With per-user claims requirement
CREATE USER my_user IDENTIFIED WITH jwt CLAIMS '{"role":"admin"}'

-- Both processor pin and claims
CREATE USER my_user IDENTIFIED WITH jwt PROCESSOR 'keycloak' CLAIMS '{"role":"admin"}'
```

The clauses may appear in either order. `SHOW CREATE USER` SHALL emit the stored clauses back so that the DDL round-trips correctly.

#### RQ.SRS-042.OAuth.SQLJWTUsers.CreateUser
version: 1.0

[ClickHouse] SHALL support creating users with JWT authentication via the SQL statement `CREATE USER <name> IDENTIFIED WITH jwt`. The statement SHALL accept two optional clauses, `PROCESSOR '<token_processor_name>'` and `CLAIMS '<json_object>'`, in either order. The user SHALL be persisted in the local access storage and SHALL be visible via `SHOW CREATE USER`.

> **Note:** Users with JWT authentication type cannot be created using SQL in ClickHouse versions prior to 26.3. `CREATE USER ... IDENTIFIED WITH jwt` was explicitly blocked. JWT users had to be defined in `users.xml` or auto-provisioned via the `token` user directory.

### PROCESSOR Clause

#### RQ.SRS-042.OAuth.SQLJWTUsers.ProcessorClause
version: 1.0

When a SQL-declared JWT user has `PROCESSOR '<name>'` set, [ClickHouse] SHALL only accept bearer tokens that are validated by the named token processor. A token that is valid according to a different processor in the chain SHALL be rejected for this user. `SHOW CREATE USER` SHALL emit the `PROCESSOR` clause with the stored processor name.

### CLAIMS Clause

#### RQ.SRS-042.OAuth.SQLJWTUsers.ClaimsClause
version: 1.0

When a SQL-declared JWT user has `CLAIMS '<json>'` set, [ClickHouse] SHALL verify that the bearer token's payload contains all the key-value pairs specified in the claims JSON object. A token that is missing a required claim or has a different value for a required claim SHALL be rejected. `SHOW CREATE USER` SHALL emit the `CLAIMS` clause with the stored JSON.

#### RQ.SRS-042.OAuth.SQLJWTUsers.ClaimsClause.NonJWTProcessor
version: 1.0

Claims can only be checked in JWTs validated by `jwt_static_key`, `jwt_static_jwks`, `jwt_dynamic_jwks` or `entra`. [ClickHouse] SHALL reject a user with `CLAIMS` set when the token is validated by any other processor (`openid`, `google`), even if the token would carry the required claims.

### ALTER USER Re-pinning

#### RQ.SRS-042.OAuth.SQLJWTUsers.AlterUser
version: 1.0

`ALTER USER <name> IDENTIFIED WITH jwt PROCESSOR '<name>'` SHALL update the stored processor pin for the user. After the ALTER, only the newly specified processor SHALL be accepted for token validation. The previous processor SHALL be rejected. The same applies to the `CLAIMS` clause. `SHOW CREATE USER` SHALL reflect the updated values.

### Authentication Flow for SQL-Declared JWT Users

SQL-declared JWT users follow a different authentication path than auto-provisioned token-directory users. The SQL user exists in the local access storage before any token arrives and carries its own per-user `token_processor_name` and `jwt_claims` fields.

#### RQ.SRS-042.OAuth.SQLJWTUsers.AuthenticationFlow
version: 1.0

When a bearer token arrives via HTTP, [ClickHouse] SHALL authenticate a SQL-declared JWT user according to the following flow:

```mermaid
flowchart TD
    Request["HTTP request with Bearer token"] --> PreAuth["Pre-auth: iterate all processors, find one that validates the token, extract username"]
    PreAuth --> UserLookup["Look up username in access storage chain"]
    UserLookup --> Found{Where is the user found?}
    Found -->|"LocalDirectory (SQL user)"| SQLPath["AuthenticationData has type=JWT"]
    Found -->|"TokenAccessStorage (auto-provisioned)"| TokenPath["Dynamic user created with processor's extracted identity"]
    Found -->|"Not found anywhere"| Rejected["Rejected: unknown user"]

    SQLPath --> CheckProc{token_processor_name set?}
    CheckProc -->|"Yes"| PinnedCheck["Re-validate token against the pinned processor only"]
    CheckProc -->|"No (empty)"| UnpinnedCheck["Accept token validated by any processor"]
    PinnedCheck -->|Pass| CheckClaims{jwt_claims set?}
    PinnedCheck -->|Fail| Rejected
    UnpinnedCheck --> CheckClaims
    CheckClaims -->|"Yes"| ClaimsMatch["Check token payload contains all required claim key-value pairs"]
    CheckClaims -->|"No"| Authenticated["Authenticated as SQL user with SQL user's grants and roles"]
    ClaimsMatch -->|Match| Authenticated
    ClaimsMatch -->|Mismatch| Rejected

    TokenPath --> Authenticated2["Authenticated as dynamic user with common_roles from config"]
```

Key properties:

- **Storage lookup order**: `LocalDirectory` (SQL users) is consulted before `TokenAccessStorage` (auto-provisioned users). If a SQL user matches the extracted username, the token directory is not consulted.
- **Processor pin**: When `token_processor_name` is set, [ClickHouse] SHALL validate the token against only that processor. When empty, any processor that validated the token during pre-auth is accepted.
- **Claims check**: When `jwt_claims` is set, [ClickHouse] SHALL verify the token payload contains all specified key-value pairs. This is an additional per-user gate independent of the processor's own claim checks.
- **Persistent grants**: SQL-declared JWT users carry their own `GRANT`s, roles, quotas, and settings profiles, unlike auto-provisioned users which only receive `common_roles` from config.

### Input Validation

#### RQ.SRS-042.OAuth.SQLJWTUsers.Validation.EmptyProcessor
version: 1.0

`CREATE USER <name> IDENTIFIED WITH jwt PROCESSOR ''` SHALL be rejected with `BAD_ARGUMENTS`. An empty processor name SHALL NOT be silently stored as an unpinned user.

#### RQ.SRS-042.OAuth.SQLJWTUsers.Validation.InvalidClaims
version: 1.0

`CREATE USER <name> IDENTIFIED WITH jwt CLAIMS '<value>'` SHALL be rejected with `BAD_ARGUMENTS` when `<value>` is not a valid JSON object. This includes plain strings (`not-json`), JSON arrays (`[]`), and malformed JSON. Only a JSON object (`{...}`) SHALL be accepted.

[ClickHouse]: https://clickhouse.com
[Grafana]: https://grafana.com
[Keycloak]: https://www.keycloak.org
[Azure]: https://azure.microsoft.com
