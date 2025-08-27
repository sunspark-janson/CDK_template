import * as cdk from 'aws-cdk-lib';
import * as lambda from 'aws-cdk-lib/aws-lambda';
import * as apigateway from 'aws-cdk-lib/aws-apigatewayv2';
import * as integrations from 'aws-cdk-lib/aws-apigatewayv2-integrations';
import * as ec2 from 'aws-cdk-lib/aws-ec2';
import * as rds from 'aws-cdk-lib/aws-rds';
import * as secretsmanager from 'aws-cdk-lib/aws-secretsmanager';
import * as iam from 'aws-cdk-lib/aws-iam';
import { Construct } from 'constructs';
import * as path from 'path';

export class CdkFastapiLambdaStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    // Create VPC with 3-layer subnet configuration
    const vpc = new ec2.Vpc(this, 'FastAPIVpc', {
      maxAzs: 2,
      subnetConfiguration: [
        {
          cidrMask: 24,
          name: 'Public',
          subnetType: ec2.SubnetType.PUBLIC,
        },
        {
          cidrMask: 24,
          name: 'Private',
          subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS,
        },
        {
          cidrMask: 24,
          name: 'Isolated',
          subnetType: ec2.SubnetType.PRIVATE_ISOLATED,
        },
      ],
    });

    // Create database credentials secret
    const dbCredentials = new rds.DatabaseSecret(this, 'DBCredentials', {
      username: 'fastapi_admin'
    });

    // Security Groups
    const lambdaSG = new ec2.SecurityGroup(this, 'LambdaSecurityGroup', {
      vpc,
      description: 'Security group for FastAPI Lambda function',
      allowAllOutbound: true,
    });

    const rdsProxySG = new ec2.SecurityGroup(this, 'RDSProxySecurityGroup', {
      vpc,
      description: 'Security group for RDS Proxy',
    });

    const rdsSG = new ec2.SecurityGroup(this, 'RDSSecurityGroup', {
      vpc,
      description: 'Security group for PostgreSQL RDS',
    });

    // Configure security group rules
    rdsProxySG.addIngressRule(lambdaSG, ec2.Port.tcp(5432), 'Allow Lambda to RDS Proxy');
    rdsSG.addIngressRule(rdsProxySG, ec2.Port.tcp(5432), 'Allow RDS Proxy to PostgreSQL');

    // Create PostgreSQL RDS instance in Isolated subnets
    const database = new rds.DatabaseInstance(this, 'PostgresDatabase', {
      engine: rds.DatabaseInstanceEngine.postgres({
        version: rds.PostgresEngineVersion.VER_16_3,
      }),
      instanceType: ec2.InstanceType.of(ec2.InstanceClass.BURSTABLE3, ec2.InstanceSize.MICRO),
      credentials: rds.Credentials.fromSecret(dbCredentials),
      vpc,
      vpcSubnets: {
        subnetType: ec2.SubnetType.PRIVATE_ISOLATED,
      },
      securityGroups: [rdsSG],
      allocatedStorage: 20,
      storageType: rds.StorageType.GP3,
      backupRetention: cdk.Duration.days(7),
      deletionProtection: false,
      databaseName: 'fastapidb',
      iamAuthentication: true,
    });

    // Create RDS Proxy
    const proxy = database.addProxy('FastAPIProxy', {
      secrets: [dbCredentials],
      vpc,
      vpcSubnets: {
        subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS,
      },
      securityGroups: [rdsProxySG],
      iamAuth: false,
      debugLogging: true,
      borrowTimeout: cdk.Duration.seconds(30),
      maxConnectionsPercent: 50,
    });

    // FastAPI Lambda Container Function with VPC configuration
    const fastapiFunction = new lambda.DockerImageFunction(this, 'FastAPIFunction', {
      code: lambda.DockerImageCode.fromImageAsset(path.join(__dirname, '../fastapi-lambda-container')),
      architecture: lambda.Architecture.ARM_64,
      timeout: cdk.Duration.seconds(30),
      memorySize: 1024,
      environment: {
        PYTHON_VERSION: '3.11',
        RDS_PROXY_ENDPOINT: proxy.endpoint,
        DB_NAME: 'fastapidb',
        DB_SECRET_ARN: dbCredentials.secretArn,
      },
      vpc,
      vpcSubnets: {
        subnetType: ec2.SubnetType.PRIVATE_WITH_EGRESS,
      },
      securityGroups: [lambdaSG],
      description: 'FastAPI application with RDS Proxy connection'
    });

    // Grant RDS Proxy connection access to Lambda
    proxy.grantConnect(fastapiFunction, 'fastapi_admin');

    // Grant Lambda access to read database secret
    dbCredentials.grantRead(fastapiFunction);

    // Grant Lambda additional permissions for RDS auth token generation
    fastapiFunction.addToRolePolicy(new iam.PolicyStatement({
      effect: iam.Effect.ALLOW,
      actions: [
        'rds:DescribeDBClusters',
        'rds:DescribeDBInstances'
      ],
      resources: ['*']
    }));

    // HTTP API Gateway (remains the same)
    const httpApi = new apigateway.HttpApi(this, 'FastAPIHttpApi', {
      apiName: 'fastapi-lambda-api',
      description: 'HTTP API for FastAPI Lambda Container with RDS',
      corsPreflight: {
        allowOrigins: ['*'],
        allowMethods: [apigateway.CorsHttpMethod.ANY],
        allowHeaders: ['*'],
      }
    });

    // Lambda Integration
    const lambdaIntegration = new integrations.HttpLambdaIntegration(
      'FastAPILambdaIntegration',
      fastapiFunction
    );

    // Add routes
    httpApi.addRoutes({
      path: '/{proxy+}',
      methods: [apigateway.HttpMethod.ANY],
      integration: lambdaIntegration,
    });

    httpApi.addRoutes({
      path: '/',
      methods: [apigateway.HttpMethod.ANY],
      integration: lambdaIntegration,
    });

    // Outputs
    new cdk.CfnOutput(this, 'HttpApiUrl', {
      value: httpApi.url!,
      description: 'HTTP API Gateway URL'
    });

    new cdk.CfnOutput(this, 'LambdaFunctionArn', {
      value: fastapiFunction.functionArn,
      description: 'FastAPI Lambda Function ARN'
    });

    new cdk.CfnOutput(this, 'DatabaseEndpoint', {
      value: database.instanceEndpoint.socketAddress,
      description: 'PostgreSQL Database Endpoint'
    });

    new cdk.CfnOutput(this, 'RDSProxyEndpoint', {
      value: proxy.endpoint,
      description: 'RDS Proxy Endpoint'
    });

    new cdk.CfnOutput(this, 'DatabaseSecretArn', {
      value: dbCredentials.secretArn,
      description: 'Database Credentials Secret ARN'
    });
  }
}
